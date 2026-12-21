# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Render batches that are outstanding together (the owner's ``render_batches``).

Without the setting, and with 1, a render batch is sent and waited for as it always was: the same
request, the same questions to the scheduler, one batch after another. With more, the executor
gives a render batch's slot back only when the scheduler shows nothing of it any more, also after
a failure and after a withdrawal; what a stopped or killed sender left is waited out before the
next batch; and the batches of one sending (product_runs.send) are outstanding together, never
more than the setting says, while the answer is the one they give one after another.

The scheduler of these tests (Cluster) is asked from several threads and runs nothing: a batch is
queued, runs, has answered and is being ended, and is gone, each for as many of the executor's
looks at it as a test says, or for as long as a test holds it there.
"""
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import test_check_executor as fixture
import test_product_runs as render_tests
from nanolize import check_executor, execution, product_batches
from nanolize import product_runs as runs
from nanolize.check_executor import CheckExecutorUnavailable, SlurmExecutor, Withdraw, Withdrawn, normalize

WAIT = 60.0  # seconds a test waits for what has to happen before it fails


def until(condition, seconds=WAIT):
    """Wait until ``condition()`` holds; AssertionError where it does not within ``seconds``."""
    end = time.monotonic() + seconds
    while not condition():
        if time.monotonic() > end:
            raise AssertionError("waited %d s in vain" % seconds)
        time.sleep(0.002)


def nap(seconds):
    """The sleep of an executor whose looks at the scheduler follow each other at once."""
    time.sleep(0.001)


def started(function, withdraw=None):
    """``function()`` in a thread of its own, the thread of a batch that its sender can withdraw where
    ``withdraw`` is given: (the thread, {"value": what it returned} or {"error": what it raised})."""
    box = {}

    def run():
        if withdraw is not None:
            check_executor._WITHDRAW.set(withdraw)  # a thread has a context of its own
        try:
            box["value"] = function()
        except BaseException as error:  # also what is no Exception: a withdrawal
            box["error"] = error
    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return thread, box


class Cluster:
    """A scheduler that runs nothing and is asked from several threads.

    A batch it took is PENDING, then RUNNING, then (its answer written into its folder) COMPLETING,
    then gone, each for as many looks at it (squeue) as ``queued``, ``running`` and ``ending`` say,
    and for as long as ``holding(job)`` says so. A cancelled batch is COMPLETING at once, without an
    answer, and gone after its ``ending`` looks. ``answer(request, number)``: what the node of the
    batch writes ({"value", "node"}; None: nothing). ``refuse(number)``: sbatch fails for that batch.
    ``silent``: squeue fails without a word of the batch. ``deaf``: that many cancels are not taken.

    ``jobs``: every batch in the order it was taken, with what it was sent with (``argv``,
    ``request``, ``record``: its job.json then, ``script``), the batches the scheduler held when it
    came (``beside``), how often it was cancelled, and whether it answered. ``most``: the most
    batches the scheduler held at once."""

    def __init__(self, answer=None, queued=0, running=1, ending=2, holding=None, refuse=None):
        self.lock = threading.RLock()
        self.answer = answer or (lambda request, number: {"value": {"answered": number}, "node": dict(fixture.HERE)})
        self.looks = {"PENDING": queued, "RUNNING": running, "COMPLETING": ending}
        self.holding, self.refuse = holding or (lambda job: False), refuse or (lambda number: False)
        self.jobs, self.calls, self.most, self.silent, self.deaf = [], [], 0, False, 0

    def held(self):
        with self.lock:
            return [job["number"] for job in self.jobs if job["state"] != "GONE"]

    def ran(self, command):
        with self.lock:
            return [argv for argv in self.calls if argv[0] == command]

    def after(self, command, then):
        """How many ``then`` commands followed the last ``command``."""
        with self.lock:
            last = max(index for index, argv in enumerate(self.calls) if argv[0] == command)
            return sum(1 for argv in self.calls[last + 1:] if argv[0] == then)

    def take(self, folder, name, argv):
        """The batch in ``folder`` called ``name`` is the scheduler's from now on: its job."""
        with self.lock:
            folder = Path(folder)
            job = {"number": len(self.jobs), "id": str(7000 + len(self.jobs)), "name": name, "folder": folder, "argv": list(argv),
                   "request": json.loads((folder / "request.json").read_text()) if (folder / "request.json").is_file() else None,
                   "record": json.loads((folder / "job.json").read_text()), "state": "PENDING", "left": dict(self.looks),
                   "script": Path(argv[-1]).read_text() if Path(argv[-1]).is_file() else None,
                   "cancelled": 0, "answered": False, "beside": self.held()}
            self.jobs.append(job)
            self.most = max(self.most, len(self.held()))
            return job

    def _shown(self, job):
        """One look at ``job``: its state, None once it is gone."""
        while job["state"] != "GONE":
            if self.holding(job):
                return job["state"]
            if job["left"][job["state"]] > 0:
                job["left"][job["state"]] -= 1
                return job["state"]
            if job["state"] == "RUNNING":
                value = self.answer(job["request"], job["number"])
                if value is not None:
                    temporary = job["folder"] / "result.json.tmp"
                    temporary.write_text(json.dumps(value))
                    os.replace(temporary, job["folder"] / "result.json")
                    job["answered"] = True
            job["state"] = {"PENDING": "RUNNING", "RUNNING": "COMPLETING", "COMPLETING": "GONE"}[job["state"]]
        return None

    def _named(self, word):
        return [job for job in self.jobs if (job["name"] == word[len("--name="):] if word.startswith("--name=")
                                             else job["id"] == word)]

    def __call__(self, argv):
        with self.lock:
            self.calls.append(list(argv))
            if argv[0] == "sinfo":
                return "batch* up\n"
            if argv[0] == "sbatch":
                if self.refuse(len(self.jobs)):
                    raise RuntimeError("Scheduler command failed: sbatch: invalid account")
                name = next(part.split("=", 1)[1] for part in argv if part.startswith("--job-name="))
                return self.take(Path(argv[-1]).parent, name, argv)["id"] + ";cluster\n"
            if argv[0] == "squeue":
                if self.silent:
                    raise RuntimeError("Scheduler command timed out: squeue")
                word = next(part for part in argv if part.startswith(("--jobs=", "--name=")))
                found = self._named(word if word.startswith("--name=") else word.split("=", 1)[1])
                if "--states=all" in argv:
                    return "".join(job["id"] + "\n" for job in found)
                return "".join(state + "\n" for state in (self._shown(job) for job in found) if state)
            if argv[0] == "scancel":
                if self.deaf:
                    self.deaf -= 1
                    raise RuntimeError("Scheduler command failed: scancel: Unable to contact slurm controller")
                for job in self._named(argv[-1]):
                    job["cancelled"] += 1
                    if job["state"] in ("PENDING", "RUNNING"):
                        job["state"] = "COMPLETING"
            return ""


BLOCK = {"kind": "video", "build": [], "commands": [{"id": "film", "tier": "full", "argv": ["true"], "outputs": ["out/a.mp4"],
                                                      "gpus": 0, "timeout": 60}]}


def plain(text, *places):
    """``text`` without what is one batch's alone: its name, and the places of its job."""
    for place in places:
        text = text.replace(str(place), "<job>")
    return re.sub(r"[0-9a-f]{32}", "<batch>", text)


class Jobs(unittest.TestCase):
    """Jobs that have settled on compute nodes like this machine; a test hands each its scheduler."""

    def setUp(self):
        fixture.NodeTests.setUp(self)
        self.addCleanup(lambda: self.assertEqual(check_executor._WAITING, set()))  # no batch is left waited for

    def settled(self, name="job", **settings):
        """The configuration of a job in a directory of its own whose owner's executor says ``settings``."""
        directory = self.base / name
        directory.mkdir(exist_ok=True)
        (directory / check_executor.STATE).write_text(json.dumps(
            {"kind": "slurm", "requested": "auto", "confirmed": True, "reason": "test", "node": fixture.HERE}))
        return {"job_dir": str(directory), "root": str(self.root), "check_executor": {"kind": "auto", "keep_alive": 0, **settings}}

    @staticmethod
    def render(executor):
        """One render batch through ``executor``, as product_runs.send sends it."""
        return executor.call("product", 60, root="/repository", block=BLOCK, renders=[], budget=30, kind=None,
                             checks=[runs.check(BLOCK, BLOCK["commands"][0])])

    @staticmethod
    def record(job):
        """The record of the cluster's ``job`` as its folder holds it now."""
        return json.loads((job["folder"] / "job.json").read_text())

    def joined(self, thread):
        thread.join(WAIT)
        self.assertFalse(thread.is_alive(), "the batch's thread did not end")

    def abandoned(self, config, cluster, pid, **more):
        """A render batch of ``config``'s job that the process ``pid`` sent and no longer waits for: its
        folder and its record as SlurmExecutor._batch leaves them while it waits, and its job with ``cluster``."""
        folder = Path(config["job_dir"]) / check_executor.BATCHES / uuid.uuid4().hex
        folder.mkdir(parents=True)
        name = "nanolize-checks-" + folder.name
        (folder / "request.json").write_text(json.dumps({"function": "product", "arguments": {}}))
        (folder / "batch.sh").write_text("#!/bin/sh\n")
        (folder / "job.json").write_text(json.dumps({"name": name, "pid": pid, "host": socket.gethostname(), "render": True}))
        job = cluster.take(folder, name, ["sbatch", "--job-name=" + name, str(folder / "batch.sh")])
        (folder / "job.json").write_text(json.dumps({**job["record"], "job_id": job["id"], **more}))
        return job


def gone_pid():
    """The id of a process that has ended."""
    process = subprocess.Popen([sys.executable, "-c", "pass"])
    process.wait()
    return process.pid


class SettingTests(unittest.TestCase):
    def test_render_batches_is_a_whole_number_from_one_to_the_most_workers(self):
        self.assertEqual([normalize({"render_batches": value})["render_batches"] for value in (1, 2, check_executor.MAX_WORKERS)],
                         [1, 2, 64])
        self.assertNotIn("render_batches", normalize({"kind": "slurm"}))
        for value in (0, -1, check_executor.MAX_WORKERS + 1, 2.0, "2", True, None, [2]):
            with self.assertRaises(ValueError, msg=value):
                normalize({"render_batches": value})
        self.assertIn("render_batches", check_executor.OPTIONS)
        # How many may be outstanding: the setting, and one without it, for no executor and for one that names no settings.
        self.assertEqual([product_batches.most(settings) for settings in (None, {}, {"render_batches": 1}, {"render_batches": 4},
                                                                           {"render_batches": True}, {"render_batches": "4"})],
                         [1, 1, 1, 4, 1, 1])
        self.assertEqual([product_batches.limit(remote) for remote in (None, object(), SimpleNamespace(settings={"render_batches": 3}))],
                         [1, 1, 3])


class SlotTests(Jobs):
    """One render batch through the executor: when its slot is its sender's again."""

    def test_without_the_setting_and_with_one_a_render_batch_is_sent_and_waited_for_as_it_always_was(self):
        seen = {}
        for name, settings in (("absent", {}), ("one", {"render_batches": 1}), ("two", {"render_batches": 2})):
            config, cluster = self.settled(name, **settings), Cluster(ending=3)
            value = self.render(SlurmExecutor(config, command=cluster, sleep=nap))
            job, = cluster.jobs
            seen[name] = {"value": value, "request": job["request"], "record": {**job["record"], "name": "<batch>"},
                          "argv": [plain(part, config["job_dir"]) for part in job["argv"]],
                          "script": plain(job["script"], config["job_dir"]),
                          "calls": [argv[0] for argv in cluster.calls], "held": cluster.held(),
                          "state": json.loads((Path(config["job_dir"]) / check_executor.STATE).read_text())}
        # The node's answer, read as soon as it is there: the batch ran at the first look and had answered at
        # the second, and the scheduler, which is still ending it, is not asked a third time nor to cancel.
        self.assertEqual(seen["absent"]["calls"], ["sbatch", "squeue", "squeue"])
        self.assertEqual(seen["absent"]["held"], [0])
        self.assertNotIn("render", seen["absent"]["record"])
        self.assertEqual(seen["one"], seen["absent"])
        # With more than one the request and the submission are the same, and the answer; the batch's record says
        # that it is a render's, and the call returns when the scheduler shows the batch no more.
        self.assertEqual({key: seen["two"][key] for key in ("value", "request", "argv", "script", "state")},
                         {key: seen["absent"][key] for key in ("value", "request", "argv", "script", "state")})
        self.assertEqual(seen["two"]["record"], {**seen["absent"]["record"], "render": True})
        self.assertEqual((seen["two"]["calls"], seen["two"]["held"]), (["sbatch"] + ["squeue"] * 5, []))
        self.assertEqual(seen["two"]["value"], {"answered": 0})

    def test_a_render_batch_that_holds_a_slot_never_stays_for_the_jobs_next_batch(self):
        sent = {}
        for keep in (0, 300):
            config, cluster = self.settled("keep-%d" % keep, render_batches=2, keep_alive=keep), Cluster()
            self.render(SlurmExecutor(config, command=cluster, sleep=nap))
            job, = cluster.jobs
            sent[keep] = ([plain(part, config["job_dir"]) for part in job["argv"]], plain(job["script"], config["job_dir"]),
                          {**job["record"], "name": "<batch>"})
            self.assertEqual(cluster.held(), [])
        # An allocation that stayed would be asked by two batches at once, or hold a slot while it waits for none.
        self.assertEqual(sent[300], sent[0])
        self.assertIn("main(sys.argv[1:])", sent[300][1])
        self.assertNotIn("serving", sent[300][2])

    def test_a_batch_that_did_not_start_is_cancelled_and_its_slot_is_waited_for(self):
        for name, settings, looks, held in (("together", {"render_batches": 2}, 5, []), ("alone", {}, 0, [0])):
            config = self.settled(name, queue_timeout=30, **settings)
            cluster, clock = Cluster(holding=lambda job: job["state"] == "PENDING", ending=4), fixture.Steady()
            with self.subTest(name=name), self.assertRaises(CheckExecutorUnavailable) as raised:
                self.render(SlurmExecutor(config, command=cluster, sleep=clock.sleep, clock=clock))
            job, = cluster.jobs
            self.assertEqual((raised.exception.cause, job["cancelled"], job["answered"]), (check_executor.QUEUE_LIMIT, 1, False))
            # The scheduler ends a cancelled batch over some looks. A render batch that holds a slot is waited for
            # until it is gone, and its record says that the slot was seen free; any other batch is not asked after.
            self.assertEqual((cluster.after("scancel", "squeue"), cluster.held()), (looks, held))
            self.assertEqual((self.record(job).get("ended"), self.record(job).get("released")), (True, True if looks else None))

    def test_a_cancel_that_was_not_taken_is_asked_again_while_the_slot_is_waited_for(self):
        config = self.settled(queue_timeout=30, render_batches=2)
        cluster, clock = Cluster(holding=lambda job: job["state"] == "PENDING", ending=2), fixture.Steady()
        cluster.deaf = 1
        with self.assertRaises(CheckExecutorUnavailable):
            self.render(SlurmExecutor(config, command=cluster, sleep=clock.sleep, clock=clock))
        job, = cluster.jobs
        self.assertEqual((len(cluster.ran("scancel")), job["cancelled"], cluster.held()), (2, 1, []))
        self.assertEqual((self.record(job).get("ended"), self.record(job).get("released")), (True, True))

    def test_a_scheduler_that_goes_on_showing_a_batch_that_answered_cannot_be_used(self):
        config = self.settled(render_batches=2)
        cluster, clock = Cluster(holding=lambda job: job["state"] == "COMPLETING"), fixture.Steady()
        with self.assertRaises(CheckExecutorUnavailable) as raised:
            self.render(SlurmExecutor(config, command=cluster, sleep=clock.sleep, clock=clock))
        self.assertRegex(str(raised.exception), r"still showed the batch \(COMPLETING\) 300 s after .* \(render_batches\)")
        self.assertIsNone(raised.exception.cause)
        job, = cluster.jobs
        # Its answer was there; what would be sent next would be outstanding beside it. It was asked to end.
        self.assertEqual((job["answered"], job["cancelled"], cluster.held()), (True, 1, [0]))
        self.assertNotIn("released", self.record(job))
        # A scheduler that does not answer the question at all is one that went silent.
        config = self.settled("silent", render_batches=2)
        cluster, clock = Cluster(), fixture.Steady()
        cluster.answer = lambda request, number: setattr(cluster, "silent", True) or {"value": {}, "node": dict(fixture.HERE)}
        with self.assertRaises(CheckExecutorUnavailable) as raised:
            self.render(SlurmExecutor(config, command=cluster, sleep=clock.sleep, clock=clock))
        self.assertEqual(raised.exception.cause, check_executor.SCHEDULER_SILENT)
        self.assertRegex(str(raised.exception), "did not answer 300 s after")

    def test_a_batch_that_is_withdrawn_is_cancelled_and_returns_when_the_scheduler_let_it_go(self):
        config = self.settled(render_batches=2)
        cluster, withdraw = Cluster(holding=lambda job: job["state"] == "PENDING", ending=5), Withdraw()
        thread, box = started(lambda: self.render(SlurmExecutor(config, command=cluster, sleep=nap)), withdraw)
        until(lambda: len(cluster.ran("squeue")) > 3)  # it waits in the queue
        self.assertTrue(thread.is_alive())
        withdraw.set()
        self.joined(thread)
        job, = cluster.jobs
        self.assertIsInstance(box.get("error"), Withdrawn)
        self.assertEqual((job["cancelled"], cluster.after("scancel", "squeue"), cluster.held()), (1, 6, []))
        self.assertEqual((self.record(job).get("ended"), self.record(job).get("released")), (True, True))
        # One that is withdrawn before the scheduler was asked to take it is never sent.
        again, withdraw = Cluster(), Withdraw()
        withdraw.set()
        thread, box = started(lambda: self.render(SlurmExecutor(config, command=again, sleep=nap)), withdraw)
        self.joined(thread)
        self.assertIsInstance(box.get("error"), Withdrawn)
        self.assertEqual((again.jobs, again.ran("sbatch")), ([], []))

    def test_a_batch_whose_answer_is_there_is_read_though_its_sender_withdraws_it_meanwhile(self):
        config = self.settled(render_batches=2)
        cluster, withdraw = Cluster(holding=lambda job: job["state"] == "COMPLETING" and not withdraw.is_set()), Withdraw()
        thread, box = started(lambda: self.render(SlurmExecutor(config, command=cluster, sleep=nap)), withdraw)
        until(lambda: cluster.jobs and cluster.jobs[0]["answered"] and len(cluster.ran("squeue")) > 4)
        withdraw.set()  # an earlier batch ended the sending while the scheduler was ending this one
        self.joined(thread)
        self.assertEqual((box.get("value"), cluster.jobs[0]["cancelled"], cluster.held()), ({"answered": 0}, 0, []))

    def test_a_stopped_senders_batch_is_cancelled_and_waited_out_before_the_jobs_next_render_batch(self):
        config = self.settled(render_batches=2)
        hold = threading.Event()
        cluster, withdraw = Cluster(holding=lambda job: job["number"] == 0 and not hold.is_set(), ending=3), Withdraw()
        thread, box = started(lambda: self.render(SlurmExecutor(config, command=cluster, sleep=nap)), withdraw)
        until(lambda: len(cluster.ran("squeue")) > 3)
        withdraw.leaving = True  # its worker is stopped: nobody waits for the scheduler
        withdraw.set()
        self.joined(thread)
        first, = cluster.jobs
        self.assertIsInstance(box.get("error"), Withdrawn)
        looks = len(cluster.ran("squeue"))
        self.assertEqual((first["cancelled"], cluster.held()), (1, [0]))  # cancelled, and the scheduler still ends it
        self.assertEqual((self.record(first).get("ended"), self.record(first).get("released")), (True, None))
        # The next render batch of the job waits until the scheduler shows nothing of it, and is sent then.
        thread, box = started(lambda: self.render(SlurmExecutor(config, command=cluster, sleep=nap)))
        until(lambda: len(cluster.ran("squeue")) > looks + 3)
        self.assertEqual((len(cluster.jobs), thread.is_alive()), (1, True))
        hold.set()
        self.joined(thread)
        self.assertEqual((box.get("value"), cluster.jobs[1]["beside"], cluster.most, cluster.held()), ({"answered": 1}, [], 1, []))
        self.assertTrue(self.record(first).get("released"))
        # A job without the setting sends its batch beside what the scheduler is still ending, as it always did.
        other = self.settled("alone")
        stale = self.abandoned(other, cluster, os.getpid(), ended=True)
        cluster.holding = lambda job: job is stale
        self.assertEqual(self.render(SlurmExecutor(other, command=cluster, sleep=nap)), {"answered": 3})
        self.assertEqual(cluster.jobs[3]["beside"], [stale["number"]])

    def test_what_a_killed_worker_left_is_cancelled_and_waited_out_before_the_next_render_batch(self):
        config, cluster, pid = self.settled(render_batches=3), Cluster(holding=lambda job: job["state"] == "RUNNING", ending=3), gone_pid()
        left = [self.abandoned(config, cluster, pid) for _ in range(3)]
        self.assertEqual((cluster.held(), cluster.most), ([0, 1, 2], 3))
        executor = SlurmExecutor(config, command=cluster, sleep=nap)
        executor.reap()  # the machinery every job has: each batch nobody waits for is cancelled
        self.assertEqual([(job["cancelled"], self.record(job).get("ended")) for job in left], [(1, True)] * 3)
        self.assertTrue(executor.left())  # the scheduler is still ending them
        self.assertEqual(cluster.held(), [0, 1, 2])
        executor.finish_renders()
        self.assertEqual((cluster.held(), executor.left(), [self.record(job).get("released") for job in left]), ([], False, [True] * 3))
        # The same before a batch is sent: cancelled, waited for, and only then is the next one the scheduler's.
        more = [self.abandoned(config, cluster, pid) for _ in range(2)]
        cluster.holding = lambda job: False
        self.assertEqual(self.render(executor), {"answered": 5})
        self.assertEqual(([job["cancelled"] for job in more], cluster.jobs[5]["beside"], cluster.held()), ([1, 1], [], []))
        # What another live process of this machine waits for is its own, as for reap.
        theirs = self.abandoned(config, cluster, os.getppid())
        cluster.holding = lambda job: job is theirs
        self.assertEqual(self.render(executor), {"answered": 7})
        self.assertEqual((theirs["cancelled"], cluster.jobs[7]["beside"]), (0, [6]))

    def test_render_batches_that_answer_beside_each_other_each_keep_what_the_other_wrote_onto_the_jobs_state(self):
        config = self.settled(render_batches=2)
        other = {**fixture.HERE, "machine": "another"}
        cluster = Cluster(
            # The first submission of each batch lands on a node of another kind, each on one of its own.
            answer=lambda request, number: ({"value": None, "node": other, "other_node": True, "host": "node-%d" % number}
                                            if number < 2 else {"value": {"answered": number}, "node": dict(fixture.HERE)}),
            holding=lambda job: job["number"] < 2 and job["state"] == "RUNNING" and len(cluster.jobs) < 2)
        threads = [started(lambda: self.render(SlurmExecutor(config, command=cluster, sleep=nap))) for _ in range(2)]
        for thread, _ in threads:
            self.joined(thread)
        self.assertEqual(sorted(box["value"]["answered"] for _, box in threads), [2, 3])
        # Both had read the job's state before either answered: each leaves its node out, and neither takes the other's away.
        state = json.loads((Path(config["job_dir"]) / check_executor.STATE).read_text())
        self.assertEqual((sorted(state["avoid"]), state["node"]), (["node-0", "node-1"], fixture.HERE))
        self.assertEqual(cluster.held(), [])


def waiting(seconds=WAIT):
    """In a batch's thread: wait until its sender withdraws it, and end as the executor ends such a
    batch. Returns whether the sender was being stopped (Withdraw.leaving)."""
    withdraw = check_executor._WITHDRAW.get()
    if not withdraw.wait(seconds):
        raise AssertionError("the batch was not withdrawn")
    return withdraw.leaving


class AheadTests(unittest.TestCase):
    """The batches of one sending, sent ahead of the answers their sender reads in its order."""

    def test_the_answers_are_read_in_the_order_of_the_sending_whatever_order_they_came_in(self):
        ended, done = [threading.Event() for _ in range(3)], []

        def plan(number):
            def start(answers):
                if number < 2:
                    self.assertTrue(ended[number + 1].wait(WAIT))  # the later batch answers first
                done.append(number)
                ended[number].set()
                return "answer-%d" % number
            return (), start
        with product_batches.Ahead(3, [plan(number) for number in range(3)]) as ahead:
            self.assertEqual([ahead.answer(number) for number in range(3)], ["answer-0", "answer-1", "answer-2"])
        self.assertEqual(done, [2, 1, 0])

    def test_a_batch_is_sent_when_the_batches_it_names_have_answered_and_with_their_answers(self):
        given, order = {}, []

        def plan(number, needs):
            def start(answers):
                order.append(number)
                given[number] = dict(answers)
                time.sleep(0.02 if number == 0 else 0)
                return "answer-%d" % number
            return needs, start
        plans = [plan(0, ()), plan(1, (0,)), plan(2, ()), plan(3, (0, 2)), plan(4, (1,))]
        with product_batches.Ahead(5, plans) as ahead:
            self.assertEqual([ahead.answer(number) for number in range(5)], ["answer-%d" % number for number in range(5)])
        self.assertEqual(given, {0: {}, 1: {0: "answer-0"}, 2: {}, 3: {0: "answer-0", 2: "answer-2"}, 4: {1: "answer-1"}})
        self.assertLess(order.index(0), order.index(1))
        self.assertLess(order.index(1), order.index(4))
        self.assertLess(max(order.index(0), order.index(2)), order.index(3))

    def test_no_more_batches_are_outstanding_than_the_limit(self):
        lock, active, most, two = threading.Lock(), [], [0], threading.Event()

        def start(answers):
            with lock:
                active.append(1)
                most[0] = max(most[0], len(active))
                if len(active) == 2:
                    two.set()
            two.wait(WAIT)  # the first waits for a second one beside it
            time.sleep(0.01)
            with lock:
                active.pop()
            return len(answers)
        with product_batches.Ahead(2, [((), start)] * 7) as ahead:
            self.assertEqual([ahead.answer(number) for number in range(7)], [0] * 7)
        self.assertEqual(most, [2])
        with product_batches.Ahead(1, [((), lambda answers: threading.current_thread().name)] * 3) as ahead:
            names = {ahead.answer(number) for number in range(3)}
        self.assertEqual(len(names), 1)  # one at a time: one thread

    def test_an_answer_that_ends_the_sending_withdraws_the_batches_after_it_and_lets_the_earlier_ones_go_on(self):
        begun, left, seen = [threading.Event() for _ in range(5)], threading.Event(), {}

        def plan(number):
            def start(answers):
                begun[number].set()
                if number == 0:  # still at work when the second batch ends the sending and the third is withdrawn
                    self.assertTrue(left.wait(WAIT))
                    seen[0] = check_executor._WITHDRAW.get().is_set()
                    return "first"
                if number == 1:
                    self.assertTrue(begun[2].wait(WAIT))
                    return "end"
                seen[number] = waiting()
                left.set()
                raise Withdrawn()
            return (), start
        with product_batches.Ahead(3, [plan(number) for number in range(5)], ends=lambda answer: answer == "end") as ahead:
            self.assertEqual([ahead.answer(0), ahead.answer(1)], ["first", "end"])
            for number in (2, 3):  # one that was withdrawn, and one that was never sent
                with self.assertRaises(LookupError):
                    ahead.answer(number)
        # The earlier batch was not withdrawn; the later one was, by a sender that goes on; the rest were never sent.
        self.assertEqual((seen, [event.is_set() for event in begun]), ({0: False, 2: False}, [True, True, True, False, False]))

    def test_the_first_error_in_the_order_of_the_sending_is_the_one_its_reader_sees(self):
        failed, seen = threading.Event(), {}

        def plan(number):
            def start(answers):
                if number == 2:
                    failed.set()
                    raise ValueError("the third batch")
                if number == 3:
                    seen[3] = waiting()
                    raise Withdrawn()
                self.assertTrue(failed.wait(WAIT))
                return number
            return (), start
        with self.assertRaisesRegex(ValueError, "the third batch"):
            with product_batches.Ahead(4, [plan(number) for number in range(5)]) as ahead:
                self.assertEqual([ahead.answer(0), ahead.answer(1)], [0, 1])  # read, though the third failed before they answered
                ahead.answer(2)
        self.assertEqual(seen, {3: False})  # a batch's failure is no stop: the sender waits for the slots

    def test_a_stop_that_a_batch_hears_is_raised_at_once_and_nobody_waits_for_the_scheduler(self):
        for stop in (execution.JobStopped("the worker stops"), execution.OperationCancelled("cancelled"), KeyboardInterrupt()):
            begun, seen = threading.Event(), {}

            def plan(number):
                def start(answers):
                    if number == 0:
                        begun.set()
                        seen[0] = waiting()
                        raise Withdrawn()
                    self.assertTrue(begun.wait(WAIT))
                    raise stop
                return (), start
            with self.subTest(stop=type(stop).__name__), self.assertRaises(type(stop)) as raised:
                with product_batches.Ahead(2, [plan(0), plan(1), plan(2)]) as ahead:
                    ahead.answer(0)  # not its turn: the first batch has not answered
            self.assertIs(raised.exception, stop)
            self.assertEqual(seen, {0: True})

    def test_a_sender_that_is_cancelled_while_it_waits_withdraws_its_batches_as_one_that_is_stopped(self):
        seen, begun = {}, threading.Event()

        def start(answers):
            begun.set()
            seen[len(seen)] = waiting()
            raise Withdrawn()

        def cancelled():
            if begun.is_set():
                raise execution.OperationCancelled("The operation was cancelled")
        with patch.object(product_batches, "_cancelled", side_effect=cancelled), patch.object(product_batches, "SLICE", 0.01), \
                self.assertRaises(execution.OperationCancelled):
            with product_batches.Ahead(2, [((), start)] * 3) as ahead:
                ahead.answer(0)
        self.assertEqual(sorted(seen.values()), [True] * len(seen))
        self.assertIn(len(seen), (1, 2))

    def test_a_batch_whose_job_runs_its_checks_here_says_so_in_its_turn_and_its_sender_waits_for_the_slots(self):
        seen = {}

        def plan(number):
            def start(answers):
                if number == 1:
                    product_batches.here()
                if number == 2:
                    seen[2] = waiting()
                    raise Withdrawn()
                return number
            return (), start
        with self.assertRaises(product_batches.Here):
            with product_batches.Ahead(3, [plan(number) for number in range(3)]) as ahead:
                self.assertEqual(ahead.answer(0), 0)
                ahead.answer(1)
        self.assertEqual(seen, {2: False})
        product_batches.here()  # in a thread that is no batch's: nothing

    def test_renders_that_conclude_nothing_from_each_other_are_sent_at_once_only_where_the_owner_lets_them(self):
        lock, active, most, threads, two = threading.Lock(), [], [0], set(), threading.Event()

        def one(item):
            with lock:
                active.append(item)
                most[0] = max(most[0], len(active))
                threads.add(threading.current_thread())
                if len(active) == 2:
                    two.set()
            self.assertTrue(two.wait(WAIT))  # the first waits for a second one beside it
            with lock:
                active.remove(item)
            return item * 10
        with patch.object(check_executor, "remote", return_value=SimpleNamespace(settings={"render_batches": 2})):
            self.assertEqual(product_batches.each([1, 2, 3, 4], one), [10, 20, 30, 40])
            self.assertEqual((most, threading.current_thread() in threads), ([2], False))
            self.assertEqual(product_batches.each([1], one), [])  # one render: its caller's own call
            # From the first render on whose batch found that the job's checks run here, the caller renders.
            self.assertEqual(product_batches.each([1, 2, 3], lambda item: product_batches.here() if item == 2 else item), [1])
        for remote in (None, SimpleNamespace(settings={}), SimpleNamespace(settings={"render_batches": 1}), object()):
            with patch.object(check_executor, "remote", return_value=remote):
                self.assertEqual(product_batches.each([1, 2, 3], one), [])

    def test_what_batches_take_together_is_estimated_by_the_slots_they_have(self):
        self.assertEqual(product_batches.estimate([10, 20, 30], 1), 60)
        self.assertEqual(product_batches.estimate([10, 20, 30], 2), 40)  # 10 then 30 in one slot, 20 in the other
        self.assertEqual(product_batches.estimate([10, 20, 30], 3), 30)
        self.assertEqual(product_batches.estimate([10, 20, 30], 64), 30)
        self.assertEqual((product_batches.estimate([], 4), product_batches.estimate([7.5], 4)), (0, 7.5))


PRODUCT = render_tests.SendTests.PRODUCT
# Six batches: three commands of a first render, and of a second one that looks where the first found files.
RENDERS = [{"name": "one", "commit": "a" * 40, "commands": ["small", "film", "other"], "trace": True},
           {"name": "two", "commit": "a" * 40, "commands": ["small", "film", "other"], "look": "one"}]
PARTS = [(entry["name"], name) for entry in RENDERS for name in entry["commands"]]
NODE = render_tests.SendTests.NODE
# The batch that is sent alone where a sending of these names no kind of node (product_runs._leader): of the first
# render's batches (the second render's wait for them) that ask for no GPU, as the first one, "other" may take
# the least time (60 seconds; "small" 600, and "film" asks for a GPU).
LEAD = PARTS[2]


def answered(renders, tools="7.0.2", **more):
    """What a batch of ``renders`` answers, every command rendered: its record with what a render's record says
    of the memory its processes held and of an output that was cut (product_runs._rendered)."""
    value = render_tests.SendTests.answered(renders, tools, **more)
    for found in value["renders"].values():
        for name, record in found["commands"].items():
            record.update({runs.MEMORY_PEAK: 100 + len(name), "output_truncated": True})
    return value


def nothing(reason="sandbox_missing"):
    return {"node": NODE, "tools": None, "seconds": 0.0, "reason": reason, "detail": "Nothing was rendered", "renders": {}}


class Remote:
    """An executor's part of product_runs.send, asked from the threads of the batches that are outstanding
    together. ``batches``: its owner's render_batches (None: its settings name none, as every executor before).
    ``answers(key, renders)``: what the batch ``key`` (its render, its command) answers, or raises;
    ``before(key)``: called first, in the batch's thread. It keeps what each batch was asked (``asked``), in
    which order they came (``order``), which were outstanding when each came (``beside``) and which had
    answered (``earlier``), the most that were outstanding (``most``), and the thread of each (``threads``)."""

    def __init__(self, answers=None, batches=None, before=None, settings=True):
        if settings:
            self.settings = {} if batches is None else {"render_batches": batches}
        self.answers = answers or (lambda key, renders: answered(renders))
        self.before = before or (lambda key: None)
        self.lock, self.asked, self.order, self.beside, self.earlier = threading.Lock(), {}, [], {}, {}
        self.active, self.done, self.most, self.threads = [], [], 0, {}

    def batch_seconds(self, seconds):
        return seconds + 120

    def call(self, function, seconds, **arguments):
        entry, = arguments["renders"]
        key = (entry["name"], entry["commands"][0])
        with self.lock:
            self.asked[key], self.beside[key], self.earlier[key] = arguments, list(self.active), list(self.done)
            self.order.append(key)
            self.active.append(key)
            self.most, self.threads[key] = max(self.most, len(self.active)), threading.current_thread()
        try:
            self.before(key)
            return self.answers(key, arguments["renders"])
        finally:
            with self.lock:
                self.active.remove(key)
                self.done.append(key)


def send(remote, renders=None, block=None, **more):
    with patch.object(check_executor, "remote", return_value=remote), \
            patch.object(runs, "product", side_effect=AssertionError("rendered here")):
        return runs.send("/repository", block or PRODUCT, renders or RENDERS, time.time() + 86400, **more)


def without_look(arguments, kind=True):
    """What a batch was asked, without the files it is to look at (and, ``kind`` False, the kind of node it is held to)."""
    return {**{key: value for key, value in arguments.items() if kind or key != "kind"},
            "renders": [{key: value for key, value in entry.items() if key != "look"} for entry in arguments["renders"]]}


def timed(**seconds):
    """PRODUCT with other time limits (and ``gpus``: other numbers of GPUs) for the commands that are named."""
    gpus = seconds.pop("gpus", {})
    return {**PRODUCT, "commands": [{**command, "timeout": seconds.get(command["id"], command["timeout"]),
                                     "gpus": gpus.get(command["id"], command["gpus"])} for command in PRODUCT["commands"]]}


class SendTests(unittest.TestCase):
    """The batches of one sending, outstanding together: what each is sent with and when, and the answer."""

    def both(self, answers=None, batches=4, renders=None, **more):
        """One sending one after another and with ``batches`` outstanding together, of batches that answer
        ``answers(key, renders)``: (the answer, the first executor, the second), the answers being equal."""
        alone, together = Remote(answers), Remote(answers, batches)
        first, second = send(alone, renders, **more), send(together, renders, **more)
        self.assertEqual(second, first)
        self.assertEqual(json.loads(json.dumps(second)), second)
        self.assertLessEqual(together.most, batches)
        self.assertTrue(set(alone.asked) <= set(together.asked), (alone.order, together.order))
        named = more.get("kind") is not None
        if not named:
            # Of a sending that names no kind of node, the batch that is sent first, alone, is the one that is held
            # to none; one after another that is the first of the sending.
            self.assertEqual(([key for key, arguments in together.asked.items() if arguments["kind"] is None],
                              [key for key, arguments in alone.asked.items() if arguments["kind"] is None]),
                             ([together.order[0]], [alone.order[0]]))
        for key, arguments in together.asked.items():
            if key not in alone.asked:
                continue  # behind the batch that ended the sending: sent ahead, withdrawn, its answer not read
            # What a batch is asked is what it was asked one after another, but for the files of other commands
            # that its ``look`` then named beside its own: a render reads its own command's. (And, where the
            # caller names no kind of node, but for which batch it is that names it.)
            self.assertEqual(without_look(arguments, named), without_look(alone.asked[key], named), key)
            look, before = arguments["renders"][0].get("look"), alone.asked[key]["renders"][0].get("look")
            self.assertEqual(look, before if not before else {key[1]: before[key[1]]}, key)
        return first, alone, together

    def test_without_the_setting_and_with_one_the_batches_are_sent_one_after_another_by_the_same_code(self):
        with patch.object(runs, "_together", side_effect=AssertionError("sent together")), \
                patch.object(product_batches, "Ahead", side_effect=AssertionError("sent ahead")):
            seen = []
            for remote in (Remote(settings=False), Remote(), Remote(batches=1)):
                answer = send(remote, envelopes={"film:out/b.mp4": ["/kept/1/b.mp4", "/kept/2/b.mp4"]})
                seen.append((answer, remote.order, remote.asked, remote.most, set(remote.threads.values())))
        self.assertEqual(seen[0][1:4], (PARTS, seen[0][2], 1))
        self.assertEqual(seen[0][4], {threading.current_thread()})
        self.assertEqual((seen[1], seen[2]), (seen[0], seen[0]))

    def test_where_no_kind_is_named_the_batch_with_the_shortest_time_limit_is_sent_alone_and_says_the_kind_of_the_others(self):
        answer, alone, together = self.both(batches=6)
        self.assertEqual(sorted(together.asked), sorted(PARTS))
        self.assertEqual((together.beside[LEAD], together.order[0]), ([], LEAD))
        for key in PARTS:
            if key != LEAD:
                self.assertIn(LEAD, together.earlier[key], key)  # sent when the one that went alone had answered
        # The first batch of the sending is held to that one's kind of node like every other; one after another
        # the first batch is the one that is held to none.
        self.assertEqual([together.asked[key]["kind"] for key in PARTS], [NODE, NODE, None, NODE, NODE, NODE])
        self.assertEqual([alone.asked[key]["kind"] for key in PARTS], [None] + [NODE] * 5)
        # A render that looks where an earlier one found files waits for the batch of that render that ran its own
        # command, and for no other batch: it is told that command's files.
        for name in ("small", "film", "other"):
            self.assertIn(("one", name), together.earlier[("two", name)])
            self.assertEqual(together.asked[("two", name)]["renders"][0]["look"], {name: ["out/%s-part.mp4" % name]})
        self.assertEqual(alone.asked[("two", "other")]["renders"][0]["look"],
                         {name: ["out/%s-part.mp4" % name] for name in ("small", "film", "other")})
        # No batch is rendered by the sender's own thread, and what a render's record says of its memory is the answer's.
        self.assertNotIn(threading.current_thread(), together.threads.values())
        self.assertEqual({(name, command): record[runs.MEMORY_PEAK] for name, found in answer["renders"].items()
                          for command, record in found["commands"].items()},
                         {key: 100 + len(key[1]) for key in PARTS})

    def test_where_the_caller_names_the_kind_as_many_batches_as_the_owner_lets_are_outstanding_at_once(self):
        kind, three = {"machine": "x86_64", "flags": "f" * 64}, threading.Event()
        renders = [{key: value for key, value in entry.items() if key != "look"} for entry in RENDERS]  # none waits for another

        def before(key):
            if len(together.active) >= 3:
                three.set()
            self.assertTrue(three.wait(WAIT), "three batches were never outstanding together")
        alone, together = Remote(), Remote(batches=3, before=before)
        self.assertEqual(send(together, renders, kind=kind, hide=["/state"]), send(alone, renders, kind=kind, hide=["/state"]))
        self.assertEqual((together.most, alone.most, sorted(together.asked)), (3, 1, sorted(PARTS)))
        self.assertEqual({key: (arguments["kind"], arguments["hide"]) for key, arguments in together.asked.items()},
                         {key: (kind, ["/state"]) for key in PARTS})
        self.assertEqual(together.asked, alone.asked)  # every request is the one it was

    def test_the_answer_is_the_one_the_batches_give_one_after_another_wherever_the_sending_ends(self):
        for batches in (2, 3, 6):
            for index in range(len(PARTS)):
                for name, end in (("nothing", lambda renders: nothing()), ("other kind", lambda renders: nothing("other_node_kind")),
                                  ("decoder", lambda renders: answered(renders, tools="6.1"))):
                    def answers(key, renders):
                        return end(renders) if PARTS.index(key) == index else answered(renders)
                    with self.subTest(batches=batches, index=index, end=name):
                        if PARTS[index] == LEAD and name != "decoder":
                            # The one case that is not the answer of one after another: the batch that was sent
                            # alone is not the first of the sending and rendered nothing. No other batch was
                            # sent, and its answer is the sending's (test_a_batch_that_was_sent_alone_...).
                            together = Remote(answers, batches)
                            self.assertEqual((send(together), together.order), (end(None), [LEAD]))
                            continue
                        answer, alone, together = self.both(answers, batches)
                        # (A first batch of another decoder is the decoder of the sending: the second one ends it.)
                        last = 1 if name == "decoder" and index == 0 else index
                        self.assertEqual(alone.order, PARTS[:last + 1])
                        self.assertEqual(answer["reason"], {"nothing": "sandbox_missing", "other kind": "other_node_kind",
                                                            "decoder": "decoder_changed"}[name])
            self.both(batches=batches)
            self.both(batches=batches, kind={"machine": "arm"}, limits={"processes": 64})

    def test_the_batches_behind_the_one_that_rendered_nothing_are_withdrawn_and_no_further_one_is_sent(self):
        kind, seen = {"machine": "x86_64", "flags": "f" * 64}, {}

        def answers(key, renders):
            return nothing() if key == PARTS[1] else answered(renders)

        def before(key):
            if key == PARTS[1]:
                until(lambda: len(together.active) == 3)  # the batches before and after it are outstanding
            elif key == PARTS[0]:
                until(lambda: PARTS[2] in seen)  # still at work when the third is withdrawn
            else:
                seen[key] = waiting()
                raise Withdrawn()
        together, alone = Remote(answers, 3, before), Remote(answers)
        renders = [{key: value for key, value in entry.items() if key != "look"} for entry in RENDERS]
        answer = send(together, renders, kind=kind)
        self.assertEqual(answer, send(alone, renders, kind=kind))
        self.assertEqual((answer["reason"], sorted(answer["renders"]["one"]["commands"])), ("sandbox_missing", ["small"]))
        # The third batch was withdrawn by a sender that goes on, which waited for it; the others were never sent.
        self.assertEqual((seen, sorted(together.asked), together.active), ({PARTS[2]: False}, sorted(PARTS[:3]), []))

    def test_an_executor_that_cannot_be_used_is_raised_in_the_batchs_turn_and_a_workers_stop_at_once(self):
        kind = {"machine": "x86_64", "flags": "f" * 64}
        renders = [{key: value for key, value in entry.items() if key != "look"} for entry in RENDERS]
        gone = CheckExecutorUnavailable("the node wrote no result", cause=check_executor.NO_RESULT)

        def failing(at, error, end=None):
            def answers(key, renders):
                if key == PARTS[at]:
                    raise error
                if end is not None and key == PARTS[end]:
                    until(lambda: PARTS[at] in remote.done)  # it answers after the later batch failed
                    return nothing()
                return answered(renders)
            return answers
        # The first batch in the order of the sending that failed is the one that is raised ...
        remote = Remote(failing(2, gone), 4)
        with self.assertRaises(CheckExecutorUnavailable) as raised:
            send(remote, renders, kind=kind)
        self.assertIs(raised.exception, gone)
        self.assertEqual(remote.active, [])
        # ... and none where an earlier batch ends the sending: its answer is the sending's, as one after another.
        remote = Remote(failing(2, gone, end=1), 4)
        answer = send(remote, renders, kind=kind)
        self.assertEqual((answer, remote.active), (send(Remote(failing(2, gone, end=1)), renders, kind=kind), []))
        self.assertEqual(answer["reason"], "sandbox_missing")
        # What stops the job's worker is raised when a batch hears it, whichever batch that is.
        for stop in (execution.JobStopped("stopped"), execution.JobCancelled("cancelled")):
            seen = {}

            def before(key):
                if key != PARTS[2]:
                    seen[key] = waiting()
                    raise Withdrawn()
                until(lambda: len(remote.active) == 3)
            remote = Remote(failing(2, stop), 3, before)
            with self.subTest(stop=type(stop).__name__), self.assertRaises(type(stop)) as raised:
                send(remote, renders, kind=kind)
            self.assertIs(raised.exception, stop)
            self.assertEqual((seen, remote.active), ({PARTS[0]: True, PARTS[1]: True}, []))  # nobody waits for the scheduler

    def test_the_originals_own_differences_are_measured_by_the_batch_that_keeps_a_file_of_each(self):
        renders = [{"name": "3", "commit": "a" * 40, "commands": ["small", "film", "other"], "keep": "/incoming/3"}]
        parts = [("3", name) for name in renders[0]["commands"]]
        own = {"small:out/a.mp4": ["/kept/small/1/a.mp4", "/kept/small/2/a.mp4", "/incoming/3/small/a.mp4"],
               "film:out/b.mp4": ["/kept/film/1/b.mp4", "/kept/film/2/b.mp4", "/incoming/3/film/b.mp4"],
               "film:out/part.mp4": ["/kept/film/1/part.mp4", "/incoming/3/film/part.mp4"]}

        def answers(key, renders):
            return answered(renders, **({"envelopes": {name: {"measured": name} for name in remote.asked[key]["envelopes"]}}
                                        if remote.asked[key].get("envelopes") else {}))
        kind = {"machine": "x86_64", "flags": "f" * 64}
        for name, envelopes, expected, waits in (
                # Each by the batch that keeps a file of it: none of them waits for another batch.
                ("own", own, [{"small:out/a.mp4": own["small:out/a.mp4"]},
                              {key: own[key] for key in ("film:out/b.mp4", "film:out/part.mp4")}, None], False),
                # One that no batch keeps a file of is of files that are there: with the last, as it was.
                ("there", {**own, "old:out/c.mp4": ["/kept/old/1/c.mp4", "/kept/old/2/c.mp4"]},
                 [{"small:out/a.mp4": own["small:out/a.mp4"]}, {key: own[key] for key in ("film:out/b.mp4", "film:out/part.mp4")},
                  {"old:out/c.mp4": ["/kept/old/1/c.mp4", "/kept/old/2/c.mp4"]}], False),
                # One that two batches keep files of: all of them with the last batch, when every other has answered.
                ("shared", {**own, "both": ["/incoming/3/small/a.mp4", "/incoming/3/film/b.mp4"]}, [None, None, "all"], True)):
            with self.subTest(name=name):
                remote = Remote(answers)
                first = send(remote, renders, kind=kind, envelopes=envelopes)
                self.assertEqual([remote.asked[key].get("envelopes") for key in parts], [None, None, envelopes])
                # (Where no batch waits, the first one answers only when the last has been sent: it was not waited for.)
                remote = Remote(answers, 3, None if waits else lambda key: key != parts[0] or until(lambda: parts[2] in remote.asked))
                second = send(remote, renders, kind=kind, envelopes=envelopes)
                self.assertEqual([remote.asked[key].get("envelopes") for key in parts],
                                 [envelopes if entry == "all" else entry for entry in expected])
                # The same measurements in the answer, in the caller's order, whichever batch made them.
                self.assertEqual(second, first)
                self.assertEqual(list(second["envelopes"]), list(envelopes))
                if waits:
                    self.assertEqual(sorted(remote.earlier[parts[2]]), sorted(parts[:2]))
        # They are in the answer when the last batch got as far as measuring, as one after another: not of a
        # sending that ended before it, and not where the last batch itself rendered nothing.
        for index in range(3):
            def ending(key, renders):
                return nothing() if key == parts[index] else answers(key, renders)
            with self.subTest(index=index):
                remote = Remote(ending)
                first = send(remote, renders, kind=kind, envelopes=own)
                remote = Remote(ending, 3)
                second = send(remote, renders, kind=kind, envelopes=own)
                self.assertEqual(second, first)
                self.assertNotIn("envelopes", second)

    def test_the_batch_that_is_sent_alone_is_the_one_with_the_shortest_time_limit_of_those_that_wait_for_no_other(self):
        parts = [{"name": name, "commands": [command]} for name, command in PARTS]
        free = [0, 1, 2]  # the first render's: each of the second render's is told what one of these found
        for name, block, expected in (
                ("the shortest time limit, of those that ask for no GPU as the first one", PRODUCT, 2),
                ("the first, where its own is the shortest", timed(small=30), 0),
                ("the earliest of several", timed(small=60), 0),
                ("the earliest of several, all alike", timed(small=60, film=60), 0),
                ("never one that asks for a GPU where the first asks for none", timed(film=1), 2),
                ("never one that asks for none where the first asks for some", timed(gpus={"small": 1}), 0),
                ("the shortest of those that ask for GPUs as the first one", timed(film=10, gpus={"small": 1}), 1),
                ("the shortest of all, where all ask for GPUs", timed(gpus={"small": 2, "other": 1}), 2)):
            with self.subTest(name):
                self.assertEqual(runs._leader(block, parts, free), expected)
                together = Remote(batches=6)
                self.assertEqual(send(together, block=block), send(Remote(), block=block))
                # It is with the executor alone, held to no kind of node, and every other batch to its kind.
                self.assertEqual((together.order[0], together.beside[PARTS[expected]]), (PARTS[expected], []))
                self.assertEqual({key: arguments["kind"] for key, arguments in together.asked.items()},
                                 {key: None if key == PARTS[expected] else NODE for key in PARTS})
        # Only a batch that waits for no other, and the first where none is named or a command has no time limit.
        self.assertEqual((runs._leader(PRODUCT, parts, [0, 1]), runs._leader(PRODUCT, parts, [0]), runs._leader(PRODUCT, parts, [])),
                         (0, 0, 0))
        self.assertEqual(runs._leader({"kind": "video", "commands": [{"id": "small"}, {"id": "other"}]}, parts, free), 0)

    def test_a_batch_that_was_sent_alone_and_rendered_nothing_ends_the_sending_with_no_other_batch_sent(self):
        together = Remote(lambda key, renders: nothing() if key == LEAD else answered(renders), 6)
        self.assertEqual((send(together), together.order, together.most, together.active), (nothing(), [LEAD], 1, []))
        # One after another the batches before it in the order were rendered first, and are in the answer.
        alone = Remote(lambda key, renders: nothing() if key == LEAD else answered(renders))
        answer = send(alone)
        self.assertEqual((answer["reason"], alone.order, sorted(answer["renders"]["one"]["commands"])),
                         ("sandbox_missing", PARTS[:3], ["film", "small"]))
        # An executor that cannot be used is raised as it is, before any other batch is sent.
        gone = CheckExecutorUnavailable("the node wrote no result", cause=check_executor.NO_RESULT)

        def failing(key, renders):
            if key == LEAD:
                raise gone
            return answered(renders)
        together = Remote(failing, 6)
        with self.assertRaises(CheckExecutorUnavailable) as raised:
            send(together)
        self.assertEqual((raised.exception, together.order, together.active), (gone, [LEAD], []))
        # The first batch of the sending, held to the kind of node of the one that went alone, on another kind:
        # it ends the sending, as a later batch does one after another, and its answer is the sending's.
        seen = {}

        def other(key, renders):
            return nothing("other_node_kind") if key == PARTS[0] else answered(renders)

        def before(key):
            if key == PARTS[1]:  # outstanding beside the first when that one ends the sending
                seen[key] = waiting()
                raise Withdrawn()
            if key == PARTS[0]:
                until(lambda: PARTS[1] in together.active)
        together = Remote(other, 2, before)
        self.assertEqual((send(together), together.order[0], sorted(together.order[1:]), seen, together.active),
                         (nothing("other_node_kind"), LEAD, sorted(PARTS[:2]), {PARTS[1]: False}, []))

    def test_a_job_whose_checks_run_here_after_all_renders_here_in_its_own_thread_one_after_another(self):
        for fallen in (0, 2, 3):
            rendered = []

            def here(root, **arguments):
                entry, = arguments["renders"]
                rendered.append(((entry["name"], entry["commands"][0]), threading.current_thread(), arguments))
                return answered(arguments["renders"])

            def answers(key, renders):
                return None if PARTS.index(key) >= fallen else answered(renders)  # the job's checks fell back
            outcomes = []
            for remote in (Remote(answers), Remote(answers, 4)):
                del rendered[:]
                with self.subTest(fallen=fallen, batches=remote.settings), patch.object(check_executor, "remote", return_value=remote), \
                        patch.object(runs, "product", side_effect=here):
                    answer = runs.send("/repository", PRODUCT, RENDERS, time.time() + 86400)
                outcomes.append((answer, [key for key, _, _ in rendered],
                                 [{key: value for key, value in arguments.items() if key != "budget"} for _, _, arguments in rendered]))
                # Every batch from the first that found it, in the order of the sending, by the thread that sends.
                self.assertEqual([key for key, _, _ in rendered], PARTS[fallen:])
                self.assertEqual({thread for _, thread, _ in rendered}, {threading.current_thread()})
                self.assertEqual(remote.active, [])
                if remote.settings and fallen == 2:
                    # Together the batch that is sent alone, the third, is asked before the first. Where it finds
                    # it, no other batch has been sent: the sender goes on one after another from the first batch
                    # of the sending, in its own thread, as without the setting.
                    self.assertEqual((remote.order, {remote.threads[key] for key in PARTS[:2]}),
                                     ([LEAD, *PARTS], {threading.current_thread()}))
            self.assertEqual(outcomes[1], outcomes[0])


def commands(count):
    return {"kind": "video", "build": [], "commands": [
        {"id": "c%d" % number, "tier": "full", "argv": ["true"], "outputs": ["out/c%d.mp4" % number], "gpus": 0, "timeout": 60}
        for number in range(1, count + 1)]}


class OnNodesTests(Jobs):
    """One sending through the executor itself: what the scheduler holds of it at any moment."""

    KIND = {**fixture.HERE, "flags": "f" * 64}

    def sending(self, config, cluster, block=None, renders=None, **more):
        block = block or commands(6)
        renders = renders or [{"name": "one", "commit": "a" * 40, "commands": [entry["id"] for entry in block["commands"]]}]
        with check_executor.active(config), patch.object(check_executor, "_command", cluster), \
                patch.object(check_executor, "POLL_SECONDS", 0.002), \
                patch.object(runs, "product", side_effect=AssertionError("rendered here")):
            return runs.send("/repository", block, renders, time.time() + 86400, **more)

    @staticmethod
    def rendering(request, number):
        return {"value": answered(request["arguments"]["renders"]), "node": dict(fixture.HERE)}

    @staticmethod
    def of(job):
        """The command of the render batch ``job``."""
        return job["request"]["arguments"]["renders"][0]["commands"][0]

    def test_no_more_batches_than_the_owner_lets_are_with_the_scheduler_until_it_has_let_each_go(self):
        for batches, most in ((None, None), (1, None), (2, 2), (3, 3), (6, 6)):
            config = self.settled("job-%s" % batches, **({} if batches is None else {"render_batches": batches}))
            # A batch that has answered is the scheduler's for some looks more; and no batch answers before the
            # scheduler has held as many at once as may be outstanding: the sending does not go on with fewer.
            cluster = Cluster(self.rendering, ending=4)
            if most:
                cluster.holding = lambda job, most=most, cluster=cluster: job["state"] == "RUNNING" and cluster.most < most
            with self.subTest(batches=batches):
                answer = self.sending(config, cluster, kind=self.KIND)
                self.assertEqual(sorted(answer["renders"]["one"]["commands"]), ["c%d" % number for number in range(1, 7)])
                self.assertEqual(answer["reason"], None)
                self.assertEqual(len(cluster.jobs), 6)
                if most:
                    self.assertEqual((cluster.most, cluster.held()), (most, []))
                    self.assertTrue(all(len(job["beside"]) < most for job in cluster.jobs))
                    self.assertTrue(all(job["record"].get("render") for job in cluster.jobs))
                else:
                    # One after another, each sent when the one before it had answered: in the order of the block.
                    self.assertEqual([self.of(job) for job in cluster.jobs], ["c%d" % number for number in range(1, 7)])
                    self.assertFalse(any("render" in job["record"] for job in cluster.jobs))
                self.assertEqual([job["cancelled"] for job in cluster.jobs], [0] * 6)

    def test_where_no_kind_is_named_the_scheduler_holds_the_first_batch_alone(self):
        config, cluster = self.settled(render_batches=4), Cluster(self.rendering, ending=3)
        answer = self.sending(config, cluster)
        self.assertEqual((answer["reason"], len(cluster.jobs), cluster.held()), (None, 6, []))
        self.assertEqual((self.of(cluster.jobs[0]), cluster.jobs[0]["beside"], cluster.jobs[1]["beside"]), ("c1", [], []))
        self.assertEqual([job["request"]["arguments"]["kind"] for job in cluster.jobs], [None] + [NODE] * 5)
        self.assertLessEqual(cluster.most, 4)
        # Where another command may take less time than the first, its batch is the one the scheduler holds alone,
        # and the first is held to its kind of node like the others.
        block = commands(6)
        block["commands"][5]["timeout"] = 30
        config, cluster = self.settled("shortest", render_batches=4), Cluster(self.rendering, ending=3)
        answer = self.sending(config, cluster, block=block)
        self.assertEqual((answer["reason"], len(cluster.jobs), cluster.held()), (None, 6, []))
        self.assertEqual((self.of(cluster.jobs[0]), cluster.jobs[0]["beside"], cluster.jobs[1]["beside"]), ("c6", [], []))
        self.assertEqual({self.of(job): job["request"]["arguments"]["kind"] for job in cluster.jobs},
                         {**{"c%d" % number: NODE for number in range(1, 6)}, "c6": None})
        self.assertEqual(sorted(answer["renders"]["one"]["commands"]), ["c%d" % number for number in range(1, 7)])
        self.assertLessEqual(cluster.most, 4)

    def test_the_batches_behind_the_one_that_rendered_nothing_are_cancelled_and_their_slots_seen_free(self):
        config = self.settled(render_batches=3)

        def node(request, number):
            return ({"value": nothing(), "node": dict(fixture.HERE)} if request["arguments"]["renders"][0]["commands"] == ["c2"]
                    else self.rendering(request, number))
        # The first batch is still at work when the second has rendered nothing and the third is cancelled.
        cluster = Cluster(node, ending=3)
        cluster.holding = lambda job: (self.of(job) == "c1" and job["state"] == "RUNNING"
                                       and not any(self.of(other) == "c3" and other["cancelled"] for other in cluster.jobs)
                                       or self.of(job) == "c3" and job["state"] == "RUNNING")
        answer = self.sending(config, cluster, kind=self.KIND)
        self.assertEqual((answer["reason"], sorted(answer["renders"]["one"]["commands"])), ("sandbox_missing", ["c1"]))
        by = {self.of(job): job for job in cluster.jobs}
        self.assertEqual(sorted(by), ["c1", "c2", "c3"])  # no further batch was sent
        self.assertEqual({name: (job["cancelled"], job["answered"]) for name, job in by.items()},
                         {"c1": (0, True), "c2": (0, True), "c3": (1, False)})
        self.assertEqual(cluster.held(), [])  # when the sending returns, the scheduler holds nothing of it
        self.assertTrue(self.record(by["c3"]).get("released"))
        # The answer is the one the batches give one after another.
        alone = Cluster(node)
        self.assertEqual(self.sending(self.settled("alone"), alone, kind=self.KIND), answer)
        self.assertEqual([self.of(job) for job in alone.jobs], ["c1", "c2"])

    def test_a_node_that_wrote_no_result_ends_the_sending_and_nothing_of_it_stays_with_the_scheduler(self):
        config = self.settled(render_batches=3)
        cluster = Cluster(lambda request, number: None if request["arguments"]["renders"][0]["commands"] == ["c2"]
                          else self.rendering(request, number), ending=3)
        cluster.holding = lambda job: self.of(job) == "c3" and job["state"] == "RUNNING"
        with patch.object(check_executor, "RESULT_POLLS", 3), self.assertRaises(CheckExecutorUnavailable) as raised:
            self.sending(config, cluster, kind=self.KIND)
        self.assertEqual(raised.exception.cause, check_executor.NO_RESULT)
        by = {self.of(job): job for job in cluster.jobs}
        self.assertEqual((by["c3"]["cancelled"], by["c3"]["answered"], cluster.held()), (1, False, []))
        self.assertTrue(all(job["answered"] or job["cancelled"] for job in cluster.jobs))

    def test_a_sender_that_is_stopped_cancels_every_batch_and_the_next_sending_waits_them_out(self):
        config = self.settled(render_batches=3)
        cluster, stopped = Cluster(self.rendering, ending=3, holding=lambda job: True), []

        def cancelled():
            looks = cluster.ran("squeue")
            if len(cluster.jobs) == 3 and all(sum("--jobs=" + job["id"] in argv for argv in looks) > 2 for job in cluster.jobs):
                stopped.append(len(cluster.jobs))
                raise execution.OperationCancelled("The operation was cancelled")
        with patch.object(product_batches, "_cancelled", side_effect=cancelled), patch.object(product_batches, "SLICE", 0.01), \
                self.assertRaises(execution.OperationCancelled):
            self.sending(config, cluster, kind=self.KIND)
        # Each was cancelled by its own thread, and nobody waited for the scheduler, which is still ending them.
        self.assertEqual(([job["cancelled"] for job in cluster.jobs], cluster.held()), ([1, 1, 1], [0, 1, 2]))
        self.assertEqual([(self.record(job).get("ended"), self.record(job).get("released")) for job in cluster.jobs],
                         [(True, None)] * 3)
        self.assertEqual(stopped, [3])
        until(lambda: not any(thread.name.startswith("nanolize-render") for thread in threading.enumerate()))  # every thread ended
        # The job goes on (a resume, the next step): what it left is waited out before a batch is sent.
        cluster.holding = lambda job: False
        answer = self.sending(config, cluster, kind=self.KIND)
        self.assertEqual((answer["reason"], len(cluster.jobs), cluster.held()), (None, 9, []))
        self.assertTrue(all(not set(job["beside"]) & {0, 1, 2} for job in cluster.jobs[3:]))
        self.assertLessEqual(cluster.most, 3)


if __name__ == "__main__":
    unittest.main()
