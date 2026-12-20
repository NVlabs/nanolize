# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A traced render is refused io_uring, and what a batch does of a render that cannot do without it.

The pictures project (product_pictures) with one difference: the program that writes its score asks
the kernel for an io_uring when it starts, as a runtime does whatever its program then needs (Node
does, three times). Under the trace of a render the tracer answers that call itself
(product_trace.wrap), so the trace follows everything the render reads: its graph is whole and its
film is held by the pictures its encoder read, where the same render traced without the refusal is
one that a trace does not follow (``no_trace``, with the kinds: ``unseen``).

A program that cannot do without an io_uring fails where it is refused one. A batch renders such a
command once more, in a fresh export, traced without the refusal (product_runs._alone), and what is
said of the command is what that render says: the reason a render had before any tracer refused
anything. A render that fails for a reason of its own is rendered twice too, and fails twice; one
that ran out of its time is rendered once, and where the batch's time ends the second render the
first one's failure stands.

The tests render, and skip themselves where the project cannot be rendered or traced; those that
need a kernel that gives an io_uring say so where it gives none.
"""
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import product_pictures as pictures
import test_product_runs as render_tests
from nanolize import product_encode, product_runs as runs, product_trace, product_trial, product_video
from nanolize.job_tools import product as job

FILM = pictures.FILM
# What the score's program does first, in each variant: it asks for an io_uring (425: the call's number) ...
ASK = ("import ctypes, os, sys\n"
       "RING = ctypes.CDLL(None, use_errno=True).syscall(425, 4, ctypes.create_string_buffer(120))\n")
ASKS = ASK + "if RING >= 0:\n    os.close(RING)\n"  # ... and goes on without one,
NEEDS = ASK + "if RING < 0:\n    sys.exit('score.py: this render cannot work without io_uring')\nos.close(RING)\n"  # or not,
FAILS = ASKS + "sys.exit('score.py: failed for a reason of its own')\n"  # or fails whatever it was answered.


def missing():
    """Why these tests cannot render here, or None: what the pictures project needs, and a python3 that can
    make a call by its number."""
    lacking = pictures.missing()
    if lacking:
        return lacking
    try:
        made = subprocess.run(["python3", "-c", ASK + "print('given' if RING >= 0 else 'none')"], capture_output=True,
                              text=True, stdin=subprocess.DEVNULL, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as error:
        return "the render of these tests needs python3: " + str(error)
    return None if made.returncode == 0 else "the render of these tests needs python3's ctypes: " + made.stderr.strip()[-200:]


MISSING = missing()


@unittest.skipIf(MISSING, MISSING)
class Refusal(render_tests.Rendering):
    """The pictures project, committed, and its three variants; each test renders in exports of its own."""

    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.top = Path(cls.temporary.name).resolve()
        cls.root = cls.top / "repository"
        pictures.project(cls.root)
        cls.head = pictures.head(cls.root)
        render_tests.unconfined_where_no_sandbox(cls)
        if not product_trace.usable()[0]:
            raise unittest.SkipTest("no trace where these tests run: " + str(product_trace.usable()[1]))
        score = (cls.root / "tools" / "score.py").read_text(encoding="utf-8")
        cls.asks, cls.needs, cls.fails = (cls.commit(name, {"tools/score.py": first + score})
                                          for name, first in (("asks", ASKS), ("needs", NEEDS), ("fails", FAILS)))

    def batch(self, commit, block=None, **more):
        """One traced render of the film in a batch of its own (product_runs.product): (the film's record, how
        each render of the batch was traced: True where its tracer refused, False where it did not)."""
        real, traced = runs.render, []

        def render(*arguments, **named):
            traced.append(named.get("refuse", True))
            return real(*arguments, **named)

        with patch.object(runs, "render", side_effect=render):
            answer = runs.product(self.root, block or pictures.block(),
                                  [{"name": "1", "commit": commit, "commands": ["film"], "trace": True, **more}], budget=900)
        self.assertIsNone(answer["reason"], answer)
        return answer["renders"]["1"]["commands"]["film"], traced

    def traced(self, commit, refuse=True, block=None):
        """One traced render of the film by product_runs.render alone: (its record, what a path of its tree is)."""
        tree, answer = self.render(block or pictures.block(), commit, trace=True, refuse=refuse)
        tools = product_video.tools()
        return answer["commands"]["film"], lambda path: product_video.is_media(str(tree / path), tools)

    def given(self, record):
        """Skip where the kernel gave the render ``record``, which was traced without the refusal, no io_uring."""
        if "io_uring" not in ((record.get("graph") or {}).get("unseen") or ()):
            self.skipTest("the kernel of this machine gave the render no io_uring: what a ring that was set up makes of "
                          "a render is not shown here")


class FollowedTests(Refusal):
    def test_a_render_that_asks_for_io_uring_is_followed_and_its_film_has_a_plan(self):
        record, kind = self.traced(self.asks)
        self.assertEqual((record["status"], record["trace"], record["graph"]["unseen"]), ("rendered", "strace", []))
        self.assertNotIn("refused", record)  # (said of a command that did not render alone)
        plan = product_encode.plan(record["graph"], FILM, kind)
        self.assertEqual((plan.get("why"), plan["pictures"], plan["inputs"]), (None, pictures.PICTURES, [pictures.SOUND]))
        # The score's program ran: what it read is in the graph, and the trace followed it to the end.
        self.assertIn("tools/score.py", record["graph"]["read"])

    def test_the_same_render_traced_without_the_refusal_has_no_plan_and_says_which_kind(self):
        record, kind = self.traced(self.asks, refuse=False)
        self.assertEqual((record["status"], record["trace"]), ("rendered", "strace"))
        self.given(record)
        self.assertEqual(record["graph"]["unseen"], ["io_uring"])
        self.assertEqual(product_encode.plan(record["graph"], FILM, kind), {"why": "no_trace", "unseen": ["io_uring"]})

    def test_a_batch_holds_its_film_by_the_pictures_and_the_refusal_changes_nothing_of_the_film(self):
        record, traced = self.batch(self.asks, visual=True, keep=str(self.top / "kept-asks"))
        self.assertEqual((record["status"], record["trace"], traced), ("rendered", "strace", [True]))
        visual = record["visual"][FILM]
        self.assertEqual((sorted(visual), visual["repeatable"]), (["inputs", "modes", "own", "pack", "plan", "repeatable"], True))
        self.assertEqual(visual["plan"]["pictures"], pictures.PICTURES)
        # An untraced render, which is refused nothing, writes the same film: the frames, the sound and the file.
        plain = runs.product(self.root, pictures.block(), [{"name": "2", "commit": self.asks, "commands": ["film"]}],
                             budget=900)["renders"]["2"]["commands"]["film"]
        self.assertEqual((plain["status"], plain["outputs"][FILM]["digest"], plain["files"][FILM]),
                         ("rendered", record["outputs"][FILM]["digest"], record["files"][FILM]))


class NeededTests(Refusal):
    def test_a_render_that_cannot_do_without_io_uring_fails_where_it_is_refused_and_says_what_was_refused(self):
        record, _ = self.traced(self.needs)
        self.assertEqual((record["status"], record["trace"], record["graph"], record["refused"]),
                         ("failed", "strace", None, ["io_uring"]))
        self.assertIn("cannot work without io_uring", record["output_tail"]["stderr"])
        # A render that fails and was refused nothing says nothing of it; nor does one that was not traced.
        own = runs.render(self.export(), render_tests.block(render_tests.shell("exit 4")), ["made"],
                          scratch=self.top / "scratch-own", trace=True)["commands"]["made"]
        self.assertEqual((own["status"], own["exit_code"], "refused" in own), ("failed", 4, False))
        _, untraced = self.render(pictures.block(), self.fails)
        self.assertEqual((untraced["commands"]["film"]["status"], "refused" in untraced["commands"]["film"]), ("failed", False))

    def test_a_batch_renders_it_once_more_without_the_refusal_and_it_ends_as_a_render_that_was_never_refused(self):
        record, traced = self.batch(self.needs, visual=True, keep=str(self.top / "kept-needs"))
        self.assertEqual(traced, [True, False])  # the second render in an export of its own, as every render
        if record["status"] != "rendered":
            # (a kernel without io_uring: the program fails both times, and what is said is the second render's)
            self.assertEqual((record["status"], "refused" in record), ("failed", False))
            self.skipTest("the kernel of this machine gave the render no io_uring: it fails with and without the refusal")
        self.assertEqual((record["trace"], record["graph"]["unseen"]), ("strace", ["io_uring"]))
        self.assertEqual(record["visual"], {FILM: {"why": "no_trace", "unseen": ["io_uring"]}})
        self.assertNotIn("refused", record)
        # What it is without this rule: the same render traced without the refusal, by itself.
        alone, _ = self.traced(self.needs, refuse=False)
        self.assertEqual((alone["status"], alone["graph"]["unseen"], alone["outputs"][FILM]["digest"]),
                         ("rendered", ["io_uring"], record["outputs"][FILM]["digest"]))
        self.assertFalse(list((self.top / "kept-needs").rglob("*.nut")))  # no pack of pictures is kept of it

    def test_a_render_that_fails_for_a_reason_of_its_own_is_rendered_twice_and_says_what_the_second_said(self):
        record, traced = self.batch(self.fails)
        self.assertEqual((traced, record["status"], record["exit_code"], record["trace"], record["graph"]),
                         ([True, False], "failed", 1, "strace", None))
        self.assertIn("failed for a reason of its own", record["output_tail"]["stderr"])
        self.assertNotIn("refused", record)
        # One that was refused nothing is rendered once, as before.
        block = render_tests.block({"id": "film", "argv": ["sh", "-c", "exit 4"], "outputs": [FILM], "timeout": 60})
        record, traced = self.batch(self.head, block=block)
        self.assertEqual((traced, record["status"], record["exit_code"]), ([True], "failed", 4))

    def test_a_command_that_ran_out_of_its_time_where_it_was_refused_is_said_as_it_is_and_rendered_once(self):
        slow = {"id": "film", "argv": ["python3", "-c", ASKS + "import time\ntime.sleep(60)\n"], "outputs": [FILM], "timeout": 4}
        record, traced = self.batch(self.head, block=render_tests.block(slow))
        self.assertEqual((traced, record["status"], record.get("reason"), "refused" in record), ([True], "timed_out", None, False))
        # So is one whose build step ran out of its time, whatever a step before it was refused.
        steps = [{"argv": ["python3", "-c", ASKS], "timeout": 60}, {"argv": ["sleep", "30"], "timeout": 1}]
        record, traced = self.batch(self.head, block={**pictures.block(), "build": steps})
        self.assertEqual((traced, record["status"], record["build"]["status"], "refused" in record),
                         ([True], "build_failed", "timed_out", False))

    def test_a_command_that_ends_well_without_its_film_where_it_was_refused_is_rendered_once_more_too(self):
        # A script that does not stop at the program that failed: the run passes, and the film is not there.
        block = pictures.block(argv=["sh", "-c", "python3 tools/score.py out/score.wav; true"])
        first = self.traced(self.needs, block=block)[0]
        self.assertEqual((first["status"], first["refused"]), ("output_missing", ["io_uring"]))
        record, traced = self.batch(self.needs, block=block)
        self.assertEqual((traced, record["status"], [entry["why"] for entry in record["missing"]], "refused" in record),
                         ([True, False], "output_missing", ["not_made"], False))

    def test_a_build_step_that_cannot_do_without_io_uring_is_built_once_more_without_the_refusal(self):
        step = {"argv": ["python3", "-c", NEEDS], "timeout": 60}
        block = {**pictures.block(), "build": [step]}
        tree, answer = self.render(block, self.head, trace=True)
        record = answer["commands"]["film"]
        self.assertEqual((answer["build"]["status"], record["status"], record["refused"]), ("failed", "build_failed", ["io_uring"]))
        record, traced = self.batch(self.head, block=block)
        self.assertEqual(traced, [True, False])
        if record["status"] != "rendered":
            self.assertEqual((record["status"], "refused" in record), ("build_failed", False))
            self.skipTest("the kernel of this machine gave the build no io_uring: it fails with and without the refusal")
        self.assertEqual((record["trace"], record["graph"]["unseen"], "refused" in record), ("strace", ["io_uring"], False))


class TimeTests(unittest.TestCase):
    """No time is asked for the second render: what a batch says where its time ends it (the renders are stood in for)."""

    FIRST = {"id": "film", "status": "failed", "exit_code": 3, "refused": ["io_uring"]}

    def alone(self, second, exported=True, left=60):
        """(How each render of a batch of the film was traced, the film's record or the batch's answer), where the first
        render is FIRST, the second ``second``, and the second export is made or not (``exported``)."""
        traced = []

        def render(tree, block, names, **named):
            traced.append(named["refuse"])
            return {"build": None, "seconds": 1.0, "commands": {"film": dict(second if len(traced) > 1 else self.FIRST)}}

        def side(directory, root, commit, deadline):
            return (Path(directory) / runs.TREE, None, None) if exported or not traced else (None, "budget_exhausted", None)

        with tempfile.TemporaryDirectory() as root, patch.object(runs, "render", side_effect=render), \
                patch.object(runs, "side", side_effect=side):
            found = runs._alone(Path(root), render_tests.block(), {"name": "1", "commit": "0" * 40, "commands": ["film"], "trace": True},
                                None, None, time.monotonic() + left, [])
        return traced, (found.get("commands") or {}).get("film") or found

    def test_the_second_render_is_the_one_that_is_said_where_it_says_anything_of_the_command(self):
        for second in ({"id": "film", "status": "rendered", "graph": {"unseen": ["io_uring"]}},
                       {"id": "film", "status": "failed", "exit_code": 1},
                       {"id": "film", "status": "timed_out"},  # (by its own limit)
                       {"id": "film", "status": "failed", "reason": "verifier_failed"}):
            traced, record = self.alone(second)
            self.assertEqual((traced, {key: value for key, value in record.items() if key != "render_seconds"}), ([True, False], second))

    def test_the_command_took_the_time_of_both_renders_and_a_refusal_that_stands_is_told_with_the_failure(self):
        rendered = self.alone({"id": "film", "status": "rendered", "graph": {"unseen": ["io_uring"]}})[1]
        stands = self.alone({"id": "film", "status": "timed_out", "reason": "budget_exhausted"})[1]
        self.assertEqual((rendered["render_seconds"], stands["render_seconds"]), (2.0, 1.0))  # (each stand-in took 1.0)
        # The first render that stands says what its tracer refused it: the freeze's problems and a trial's row say it on.
        problems = job._rendered({"renders": {"1": {"build": None, "commands": {"film": stands}}}}, ["1"], ["film"])
        self.assertEqual((problems[0]["status"], problems[0]["refused"]), ("failed", ["io_uring"]))
        row = product_trial._row({"build": None, "seconds": 1.0, "commands": {"film": stands}}, {"id": "film"}, "local")
        self.assertEqual((row["status"], row["refused"]), ("failed", ["io_uring"]))
        self.assertNotIn("refused", product_trial._row({"build": None, "commands": {"film": rendered}}, {"id": "film"}, "local"))

    def test_the_first_render_stands_where_the_batchs_time_ends_before_the_second_says_anything(self):
        # A second render that the batch's end cut, an export that could not be made any more, and a batch whose
        # time had ended when the first render was done: the first one is a render of the command, and it failed.
        cut = {"id": "film", "status": "timed_out", "reason": "budget_exhausted"}
        for traced, record in (self.alone(cut), self.alone(cut, exported=False), self.alone(cut, left=0)):
            self.assertEqual({key: value for key, value in record.items() if key != "render_seconds"}, self.FIRST, traced)
        self.assertEqual([self.alone(cut)[0], self.alone(cut, exported=False)[0], self.alone(cut, left=0)[0]],
                         [[True, False], [True], [True]])


if __name__ == "__main__":
    unittest.main()
