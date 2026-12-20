# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""``nanolize product-replay``: the recorded steps of a product job, run again by an author in its workspace.

An author is handed the commands that the original's render ran for its unit (feedback.product.replay). It ran
them in a loop or a pipe of its own, and a shell answers for the last command of either alone: a step that
failed was hidden behind a command that said success, and the author handed in a change it had not rendered.
The command runs the steps by the replay engine (product_segments.replay) and says of every step how it
ended, with a status that is not 0 where one did not run. Three faults of the engine are closed before an
author runs it, and each is held here:

- a command that a signal ended in the original's render has not ``ran`` when it ends by itself now;
- no file of the author's workspace is removed: a file that stood where a step writes has to be another file
  when the step has ended, or the step is failed;
- no value of a variable of the original's render is in what an author is handed: the names are, and the step
  runs in the environment the author starts the command in, with the contract's declared one over it.

And the author's prompt names the command and says what a loop or a pipe of the author's own hides.
"""
import contextlib
import io
import json
import os
from pathlib import Path
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock

import product_film as film
import test_product_authors as authors
from test_product_segments import run, step, written
from nanolize import cli, product_segments, product_trace, rewrite
from nanolize.job_tools import product_steps

COMMAND = "/python -P -m nanolize product-replay"
# The paragraph of author.product.running on the command, sentence by sentence; %s: the command's line.
RUN = ("Run the recorded commands with %s at the top of this workspace: it runs the steps feedback.product.replay lists, "
       "in their order (all of them, or those whose numbers you put after it), each in its directory, with its pipes and "
       "the files on its standard streams as the recording has them (a row's recorded holds that, for the command to "
       "read), in the environment you start it in with the contract's over it.")
LINES = ("It prints one line a step, ran, failed (with how the step ended and how the original's did, and below it what "
         "the step printed last) or not run (with why), and ends with status 0 only where every step ran (1: a step did "
         "not; 2: the command itself could not run): read its status and its lines.")
LOOP = ("Do not run the recorded commands in a loop or a pipe of your own in its place: a shell's loop and a pipe return "
        "the status of their last command alone, and a step that failed before it is hidden.")
BUILT = ("The command builds nothing, and a step starts its program as it stands here: where a program is built from files "
         "you changed, build it again first, by the contract's build steps or as the project's launcher does, or the step "
         "runs the old one and its line says ran all the same.")
KEPT = ("The command removes no file of this workspace: where a file that a step is to write stood there before and is "
        "still that file afterwards, the step is failed, and you remove the file and run the step again.")
NAMES = ("Of the variables the project's launcher gave a step you are handed the names and not the values: the step's "
         "line names them, the step has them only as your environment does, and where it needs one you set it as the "
         "launcher does before you start the command.")
PARAGRAPH = " ".join((RUN, LINES, LOOP, BUILT, KEPT, NAMES))
TOOK = r"\d+\.\d s"  # how long a step took, in its line
THEN = 1_700_000_000 * 10 ** 9  # a time of a file, in nanoseconds: a whole second of some years ago
BEHIND = "not run (a step before it did not run as the original's did)"


def graph_of(steps, command="film", logs=1):
    """The graph of a recorded render with these steps, written by hand: the command's own, as a job keeps it."""
    made = {name: {"step": one["id"], "inputs": list(one["reads"])} for one in steps for name in one["writes"]}
    return {**written(steps, made), "command": command, "launchers": [{"log": number} for number in range(logs)]}


class EngineTests(unittest.TestCase):
    """The two rules of the engine itself (product_segments.replay)."""

    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="nanolize-replay-test-")
        self.addCleanup(scratch.cleanup)
        self.tree = Path(scratch.name).resolve() / "tree"
        self.tree.mkdir()

    def replay(self, steps, **more):
        return product_segments.replay(self.tree, graph_of(steps), [one["id"] for one in steps], timeout=30, **more)

    def test_a_command_that_a_signal_ended_in_the_trace_has_run_only_where_a_signal_ends_it_again(self):
        # exit None: a signal ended the command in the original's render, and a graph keeps no status of it.
        quiet = self.replay([step(0, [], runs=[run(["sh", "-c", "exit 0"], exit=None)])])[0]
        self.assertEqual((quiet["status"], quiet["exit"]), ("failed", [0]))
        again = self.replay([step(0, [], runs=[run(["sh", "-c", "kill -TERM $$"], exit=None)])])[0]
        self.assertEqual((again["status"], again["exit"]), ("ran", [-signal.SIGTERM]))
        # The other way round too: one that ended by itself then has not run when a signal ends it now.
        killed = self.replay([step(0, [], runs=[run(["sh", "-c", "kill -TERM $$"])])])[0]
        self.assertEqual((killed["status"], killed["exit"]), ("failed", [-signal.SIGTERM]))
        # A writer whose reader left, as a trace records it: the pipe ends it again.
        piped = self.replay([step(0, [], runs=[run(["yes"], stdout=0, exit=None), run(["head", "-n", "1"], stdin=0)],
                                  channels=[{"kind": "pipe"}])])[0]
        self.assertEqual((piped["status"], piped["exit"]), ("ran", [-signal.SIGPIPE, 0]), piped)
        # A step of several commands has run only where each ended as it did.
        mixed = self.replay([step(0, [], runs=[run(["sh", "-c", "exit 0"], exit=None), run(["true"])])])[0]
        self.assertEqual((mixed["status"], mixed["exit"]), ("failed", [0, 0]))

    def test_no_file_of_a_tree_that_is_kept_is_removed_and_one_the_step_left_as_it_stood_fails_the_step(self):
        mine = self.tree / "seg.raw"
        mine.write_text("the author's own")
        os.utime(mine, ns=(THEN, THEN))
        quiet = step(0, ["true"], writes=["seg.raw"])
        row = self.replay([quiet], keep=True)[0]
        self.assertEqual((row["status"], row["unwritten"], row["exit"]), ("failed", ["seg.raw"], [0]))
        self.assertNotIn("missing", row)
        self.assertEqual((mine.read_text(), mine.stat().st_mtime_ns), ("the author's own", THEN))  # with its own time, too
        # A step that fails by itself leaves it too, and so does one that is stopped.
        broken = step(0, [], writes=["seg.raw"], runs=[run(["sh", "-c", "exit 4"])])
        self.assertEqual(self.replay([broken], keep=True)[0]["exit"], [4])
        slow = step(0, [], writes=["seg.raw"], runs=[run(["sleep", "30"])])
        self.assertEqual(product_segments.replay(self.tree, graph_of([slow]), [0], timeout=1, keep=True)[0]["status"], "timed_out")
        self.assertEqual((mine.read_text(), mine.stat().st_mtime_ns), ("the author's own", THEN))
        # While a step runs, the time of the file is set back: a step that writes the same bytes into it has run,
        # though it wrote in the instant the file was written in, on a file system that keeps whole seconds too.
        looks = step(0, [], writes=["seg.raw"], runs=[run([sys.executable, "-c", (
            "import os; open('seen.txt', 'w').write(str(os.stat('seg.raw').st_mtime_ns))")])])
        self.assertEqual(self.replay([looks], keep=True)[0]["unwritten"], ["seg.raw"])
        self.assertEqual(((self.tree / "seen.txt").read_text(), mine.stat().st_mtime_ns),
                         (str(THEN - product_segments.BACK), THEN))
        same = step(0, [], writes=["seg.raw"], runs=[run(["sh", "-c", 'printf "%s" "the author\'s own" > seg.raw'])])
        for _ in range(3):
            row = self.replay([same], keep=True)[0]
            self.assertEqual((row["status"], mine.read_text()), ("ran", "the author's own"), row)
        self.assertGreater(mine.stat().st_mtime_ns, THEN)
        # A step that writes it has run: the file is the step's now.
        writes = step(0, [], writes=["seg.raw"], runs=[run(["sh", "-c", "echo new > seg.raw"])])
        row = self.replay([writes], keep=True)[0]
        self.assertEqual((row["status"], mine.read_text()), ("ran", "new\n"), row)
        # One that removes it and writes nothing left it missing, as in any tree.
        removes = step(0, [], writes=["seg.raw"], runs=[run(["rm", "seg.raw"])])
        row = self.replay([removes], keep=True)[0]
        self.assertEqual((row["status"], row["missing"]), ("failed", ["seg.raw"]))
        self.assertNotIn("unwritten", row)
        # Where nothing stood, a step that writes nothing left its file missing, and one that writes has run.
        self.assertEqual(self.replay([quiet], keep=True)[0]["missing"], ["seg.raw"])
        self.assertEqual(self.replay([writes], keep=True)[0]["status"], "ran")
        # (A tree that is the caller's own build is cleared of what the step makes, as it was: the old file is
        # never taken for a new one there.)
        self.assertEqual(self.replay([quiet])[0]["missing"], ["seg.raw"])
        self.assertFalse(mine.exists())


class Workspace(unittest.TestCase):
    """An authoring workspace as a call of a product job finds it: its files, the contract, the feedback."""

    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="nanolize-replay-test-")
        self.addCleanup(scratch.cleanup)
        self.top = Path(scratch.name).resolve() / "workspace"
        (self.top / rewrite.CONTROL).mkdir(parents=True)
        (self.top / "sub").mkdir()

    def hand(self, steps, block=None, private=(), logs=1, **more):
        """Write the feedback of a call whose unit has ``steps`` (of a graph written by hand) as a job writes its
        list (product_steps.told: a row with what ``recorded`` gives of the step), and the contract with the product
        ``block``. Returns the list."""
        graph, block = graph_of(steps, logs=logs), block or {}
        rows = [{"step": one["id"], "cwd": one["cwd"],
                 "commands": [product_steps.shown(words, list(private)) for words in one["commands"]],
                 **product_steps.recorded(one, graph, list(private), {"block": block})} for one in steps]
        (self.top / rewrite.CONTROL / "feedback.json").write_text(json.dumps({"product": {"replay": rows, **more}}))
        (self.top / rewrite.CONTROL / "contract.json").write_text(json.dumps({"mode": "product", "product": block}))
        return rows

    def handed(self):
        return (self.top / rewrite.CONTROL / "feedback.json").read_text()

    def command(self, *words, env=None, without=()):
        """``nanolize product-replay`` with ``words``, started at the top of the workspace with ``env`` in its
        environment and ``without`` out of it: its status, what it printed, what it wrote of an error."""
        printed, errors, before = io.StringIO(), io.StringIO(), os.getcwd()
        os.chdir(self.top)
        try:
            with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(errors), \
                    unittest.mock.patch.dict(os.environ, env or {}):
                for name in without:
                    os.environ.pop(name, None)
                status = cli.main(["product-replay", *map(str, words)])
        finally:
            os.chdir(before)
        return status, printed.getvalue(), errors.getvalue()


class CommandTests(Workspace):
    def test_a_step_that_fails_is_named_and_the_command_ends_with_1_where_a_pipe_of_the_author_s_own_ends_with_0(self):
        first = step(0, [], writes=["one.txt"], runs=[run(["sh", "-c", "echo one > one.txt"])])
        # A scene program that fails into the pipe of an encoder that ends well.
        failing = step(1, [], runs=[run(["sh", "-c", "echo 'scene: no such shot' >&2; exit 3"], stdout=0),
                                    run(["cat"], stdin=0)], channels=[{"kind": "pipe"}])
        last = step(2, [], writes=["two.txt"], runs=[run(["sh", "-c", "echo two > two.txt"])])
        self.hand([first, failing, last])
        status, printed, errors = self.command()
        lines = printed.splitlines()
        self.assertEqual((status, errors, len(lines)), (1, "", 5), printed)
        self.assertRegex(lines[0], r"^step 0: ran \(exit 0; %s\)$" % TOOK)
        self.assertRegex(lines[1], r"^step 1: failed \(exit 3, exit 0, where the original's ended with exit 0, exit 0; %s\)$" % TOOK)
        self.assertEqual(lines[2:], ["    scene: no such shot", "step 2: " + BEHIND, "1 of 3 steps ran as the original's did"])
        self.assertEqual(((self.top / "one.txt").read_text(), (self.top / "two.txt").exists()), ("one\n", False))
        # The same two commands in a pipe of the author's own: the shell answers for the last one, and so does a
        # loop over the list's commands whose last one ends well.
        own = subprocess.run(["sh", "-c", "sh -c 'echo scene: no such shot >&2; exit 3' | cat"], capture_output=True, timeout=60)
        loop = subprocess.run(["sh", "-c", "for line in 'exit 3' 'exit 0'; do sh -c \"$line\"; done"], capture_output=True, timeout=60)
        self.assertEqual((own.returncode, loop.returncode), (0, 0))
        # Every step ran: 0, and each line says so.
        self.hand([first, last])
        status, printed, _ = self.command()
        self.assertEqual((status, printed.splitlines()[-1]), (0, "2 of 2 steps ran as the original's did"))
        self.assertEqual((self.top / "two.txt").read_text(), "two\n")

    def test_a_step_that_a_signal_ended_in_the_original_s_render_is_failed_where_it_ends_by_itself(self):
        self.hand([step(0, [], runs=[run(["sh", "-c", "exit 0"], exit=None)])])
        status, printed, _ = self.command()
        self.assertEqual(status, 1)
        self.assertRegex(printed.splitlines()[0], r"^step 0: failed \(exit 0, where the original's ended with a signal; %s\)$" % TOOK)
        self.hand([step(0, [], runs=[run(["sh", "-c", "kill -KILL $$"], exit=None)])])
        status, printed, _ = self.command()
        self.assertEqual(status, 0)
        self.assertRegex(printed.splitlines()[0], r"^step 0: ran \(signal 9; %s\)$" % TOOK)

    def test_a_file_of_the_workspace_that_stands_where_a_step_writes_is_not_removed(self):
        (self.top / "out.txt").write_text("the author's own")
        (self.top / "other.txt").write_text("another file")
        self.hand([step(0, ["true"], writes=["out.txt"])])
        status, printed, _ = self.command()
        self.assertEqual(status, 1)
        self.assertRegex(printed.splitlines()[0], r"^step 0: failed \(it ended as the original's did, exit 0, and left out.txt "
                                                  r"as it stood before the step: remove it and run the step again; %s\)$" % TOOK)
        self.assertEqual(((self.top / "out.txt").read_text(), (self.top / "other.txt").read_text()),
                         ("the author's own", "another file"))
        # A step that fails leaves it as well, and so does a step that is not run.
        self.hand([step(0, [], writes=["out.txt"], runs=[run(["sh", "-c", "exit 1"])]), step(1, ["true"], writes=["other.txt"])])
        self.assertEqual(self.command()[0], 1)
        self.assertEqual(((self.top / "out.txt").read_text(), (self.top / "other.txt").read_text()),
                         ("the author's own", "another file"))
        # Removed by the author, as the line says, the step is failed for the file it does not write ...
        (self.top / "out.txt").unlink()
        self.hand([step(0, ["true"], writes=["out.txt"])])
        status, printed, _ = self.command()
        self.assertEqual(status, 1)
        self.assertRegex(printed.splitlines()[0], r"^step 0: failed \(it ended as the original's did, exit 0, and did not write "
                                                  r"out.txt; %s\)$" % TOOK)
        # ... and a step that writes it has run, over a file of the workspace too.
        (self.top / "out.txt").write_text("the author's own")
        self.hand([step(0, [], writes=["out.txt"], runs=[run(["sh", "-c", "echo made by the step > out.txt"])])])
        self.assertEqual(self.command()[0], 0)
        self.assertEqual((self.top / "out.txt").read_text(), "made by the step\n")

    def test_no_value_of_a_variable_of_the_original_s_render_is_in_what_an_author_is_handed(self):
        root = product_trace.ROOT
        given = {"NANOLIZE_TEST_TOKEN": "s3cret-of-the-owner", "PATH": "/job/own/bin:/usr/bin", "LEVEL": "level-of-the-launcher",
                 "ASSETS": root + "/assets:" + root + "/more", "TWICE": root + "/a " + root + "/b", "HERE": root,
                 "WHERE": root + "/sub"}
        line = ('printf "%s|%s|%s|%s|%s" "${NANOLIZE_TEST_TOKEN-none}" "${LEVEL-none}" "$HERE" "$WHERE" "${GONE-unset}" '
                "> seen.txt")
        rows = self.hand([step(0, [], writes=["sub/seen.txt"], runs=[
            run(["sh", "-c", line], cwd="sub", env={"set": given, "unset": ["GONE"]})])])
        for value in ("s3cret-of-the-owner", "/job/own/bin", "level-of-the-launcher", root + "/assets", root + "/a"):
            self.assertNotIn(value, self.handed())
        # The names are handed, and a value that is a path of the tree and nothing else: a place of the workspace.
        self.assertEqual(rows[0]["recorded"]["runs"][0]["env"], {
            "set": {"HERE": root, "WHERE": root + "/sub"}, "unset": ["GONE"],
            "untold": ["ASSETS", "LEVEL", "NANOLIZE_TEST_TOKEN", "PATH", "TWICE"]})
        # The step runs in the author's own environment: a variable it has there, and none where it has none.
        status, printed, _ = self.command(env={"LEVEL": "the author's", "GONE": "here"}, without=["NANOLIZE_TEST_TOKEN"])
        self.assertEqual(status, 0, printed)
        self.assertEqual((self.top / "sub" / "seen.txt").read_text(),
                         "none|the author's|%s|%s|unset" % (self.top, self.top / "sub"))
        self.assertRegex(printed.splitlines()[0], r"^step 0: ran \(exit 0; %s\); the project's launcher gave the original's "
                                                  r"ASSETS, LEVEL, NANOLIZE_TEST_TOKEN, PATH, TWICE, which this step had "
                                                  r"only as your environment has them$" % TOOK)
        for value in ("s3cret-of-the-owner", "/job/own/bin", "level-of-the-launcher"):
            self.assertNotIn(value, printed)
        # A step that failed is told the names too; and of many names a feedback gives some and counts the others.
        many = {"V%02d" % number: "value-%d" % number for number in range(product_steps.MAX_UNTOLD + 3)}
        rows = self.hand([step(0, [], runs=[run(["sh", "-c", "exit 1"], env={"set": many, "unset": []})])])
        env = rows[0]["recorded"]["runs"][0]["env"]
        self.assertEqual((env["set"], len(env["untold"]), env["untold_more"]), ({}, product_steps.MAX_UNTOLD, 3))
        self.assertNotIn("value-", self.handed())
        status, printed, _ = self.command()
        self.assertEqual(status, 1)
        self.assertIn("V00, V01, ", printed.splitlines()[0])
        self.assertTrue(printed.splitlines()[0].endswith("V11 and 3 more, which this step had only as your environment has them"))

    def test_a_step_s_launcher_has_the_author_s_environment_with_the_contract_s_declared_one_over_it(self):
        line = 'printf "%s %s %s" "$WHO" "$ALL" "$OWN"'
        build = step(0, [], writes=["built.txt"], runs=[run(["sh", "-c", line + " > built.txt"])], log=0)
        command = step(1, [], writes=["ran.txt"], runs=[run(["sh", "-c", line + " > ran.txt"])], log=1)
        block = {"env": {"WHO": "the block", "ALL": "block"}, "build": [{"argv": ["sh", "build.sh"], "env": {"WHO": "the build"}}],
                 "commands": [{"id": "other", "argv": ["./other.sh"], "env": {"WHO": "another command"}},
                              {"id": "film", "argv": ["./render.sh"], "env": {"WHO": "the command"}}]}
        rows = self.hand([build, command], block=block, logs=2)
        self.assertEqual([row["recorded"]["under"] for row in rows], [["build", 0], ["command", "film"]])
        for value in ("the block", "the build", "the command"):  # the contract states them, the list does not
            self.assertNotIn(value, self.handed())
        status, printed, _ = self.command(env={"WHO": "the author", "ALL": "author", "OWN": "own"})
        self.assertEqual(status, 0, printed)
        self.assertEqual(((self.top / "built.txt").read_text(), (self.top / "ran.txt").read_text()),
                         ("the build block own", "the command block own"))
        # A workspace whose contract declares no environment: the author's own.
        self.hand([build, command], logs=2)
        self.assertEqual(self.command(env={"WHO": "the author", "ALL": "author", "OWN": "own"})[0], 0)
        self.assertEqual((self.top / "ran.txt").read_text(), "the author author own")

    def test_a_step_the_recording_cannot_run_on_its_own_is_not_run_and_the_command_says_so(self):
        told = "step %d: not run (the recording cannot run this step on its own: the declared command runs it)"
        private = ["/job/private"]
        unfit = step(0, ["true"], replayable=False, why="The launcher itself wrote into the pipe of a command of this step.")
        named = step(0, [], runs=[run(["sh", "-c", "true", "--log=/job/private/render.log"])])
        less = {key: value for key, value in step(0, ["true"]).items() if key not in ("runs", "channels")}  # a job that recorded less
        for one in (unfit, named, less):
            rows = self.hand([one, step(1, ["true"])], private=private)
            self.assertEqual((sorted(rows[0]), "recorded" in rows[1]), (["commands", "cwd", "step"], True), rows[0])
            self.assertNotIn("/job/private", self.handed())
            status, printed, _ = self.command()
            self.assertEqual((status, printed.splitlines()), (1, [told % 0, "step 1: " + BEHIND,
                                                                  "0 of 2 steps ran as the original's did"]))
            # The steps behind it are the author's to run by their numbers.
            status, printed, _ = self.command(1)
            self.assertEqual((status, printed.splitlines()[-1]), (0, "1 of 1 steps ran as the original's did"))
        # A program that lies in a place of the job's own is not named: the command's first word is looked for here.
        rows = self.hand([step(0, [], writes=["made.txt"], runs=[
            run(["sh", "-c", "echo made > made.txt"], program="/job/private/bin/sh")])], private=private)
        self.assertEqual(rows[0]["recorded"]["runs"][0]["program"], "")
        self.assertNotIn("/job/private", self.handed())
        self.assertEqual(self.command()[0], 0)
        self.assertEqual((self.top / "made.txt").read_text(), "made\n")
        # What no longer fits the workspace is said in the step's line.
        self.hand([step(0, [], runs=[run(["./build/scene", "8"], program=product_trace.ROOT + "/build/scene")])])
        status, printed, _ = self.command()
        self.assertEqual((status, printed.splitlines()[0]), (1, "step 0: not run (its program is not here: build it first, by "
                                                                "the contract's build steps or as the project's launcher does)"))
        self.hand([step(0, [], runs=[run(["true"], cwd="gone")])])
        self.assertEqual(self.command()[1].splitlines()[0], "step 0: not run (the directory it ran in is not in this workspace)")

    def test_the_steps_named_are_run_in_the_list_s_order_and_what_the_list_does_not_hold_is_refused(self):
        steps = [step(number, [], runs=[run(["sh", "-c", "echo %d >> order.txt" % number])]) for number in range(3)]
        self.hand(steps, replay_more=4)
        status, printed, _ = self.command(2, 0)
        self.assertEqual((status, (self.top / "order.txt").read_text()), (0, "0\n2\n"))
        self.assertEqual(printed.splitlines()[-1], "2 of 2 steps ran as the original's did")
        # All of them, with what the list leaves out.
        status, printed, _ = self.command()
        self.assertEqual(printed.splitlines()[-1], "3 of 3 steps ran as the original's did; 4 more recorded steps are not in "
                                                   "the feedback's list, and the declared commands run them")
        status, printed, errors = self.command(1, 7)
        self.assertEqual((status, printed), (2, ""))
        self.assertIn("The feedback lists no recorded step 7: its steps are 0, 1, 2.", errors)
        self.assertEqual((self.top / "order.txt").read_text(), "0\n2\n0\n1\n2\n")  # nothing was run
        # A workspace whose feedback lists no steps (a job that recorded none, a call without feedback): 2, with
        # what to run.
        for feedback in ({"product": {"unit": {"ids": ["unit-a"]}}}, None):
            path = self.top / rewrite.CONTROL / "feedback.json"
            path.write_text(json.dumps(feedback)) if feedback else path.unlink()
            status, printed, errors = self.command()
            self.assertEqual((status, printed), (2, ""))
            self.assertIn("lists no recorded steps (feedback.product.replay in .nanolize-rewrite/feedback.json): run the "
                          "declared commands of the contract.", errors)
        # A list that is not as a job writes it is an error of the command, never a step that ran.
        path.write_text(json.dumps({"product": {"replay": [{"step": 0, "commands": [["true"]], "recorded": {"runs": [{"cwd": "."}]}}]}}))
        status, printed, errors = self.command()
        self.assertEqual((status, printed), (2, ""))
        self.assertIn("is not as a job writes it", errors)

    def test_a_step_has_the_time_the_contract_gives_a_command_and_its_answer_can_be_read_as_json(self):
        block = {"commands": [{"id": "film", "argv": ["./render.sh"], "timeout": 1}], "build": [{"argv": ["true"], "timeout": 2}]}
        self.hand([step(0, [], runs=[run(["sh", "-c", "sleep 4"])]), step(1, ["true"])], block=block)
        status, printed, _ = self.command()
        self.assertEqual((status, printed.splitlines()), (1, [
            "step 0: failed (it had not ended after 2 s, the time a step has here, and was stopped: --timeout gives a step more)",
            "step 1: " + BEHIND, "0 of 2 steps ran as the original's did"]))
        status, printed, _ = self.command("--timeout", 30, "--json")
        answer = json.loads(printed)
        self.assertEqual((status, answer["operation"], answer["workspace"], answer["timeout"], answer["ran"]),
                         (0, "product_replay", str(self.top), 30.0, 2))
        self.assertEqual([(row["step"], row["status"], row["exit"]) for row in answer["steps"]], [(0, "ran", [0]), (1, "ran", [0])])

    def test_the_command_asked_to_end_ends_the_step_s_processes_and_puts_back_the_time_of_a_file_it_set_back(self):
        # An author's harness ends a command that takes too long: the step's processes are in sessions of their
        # own (the engine ends them together at its time limit), and would go on rendering behind the author.
        (self.top / "out.txt").write_text("the author's own")
        os.utime(self.top / "out.txt", ns=(THEN, THEN))
        self.hand([step(0, [], writes=["out.txt"], runs=[run(["sh", "-c", "echo $$ > pid.txt; sleep 300"])])])
        for number in (signal.SIGTERM, signal.SIGHUP):
            with self.subTest(signal=number):
                started = subprocess.Popen([sys.executable, "-P", "-m", "nanolize", "product-replay"], cwd=self.top,
                                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)
                self.addCleanup(lambda started=started: started.poll() is None and started.kill())
                until = time.monotonic() + 60
                while not (self.top / "pid.txt").is_file() or not (self.top / "pid.txt").read_text().strip():
                    self.assertLess(time.monotonic(), until, "the step did not start")
                    time.sleep(0.05)
                pid = int((self.top / "pid.txt").read_text())
                self.assertEqual((self.top / "out.txt").stat().st_mtime_ns, THEN - product_segments.BACK)
                started.send_signal(number)
                started.communicate(timeout=60)
                self.assertEqual(started.returncode, 128 + number)
                with self.assertRaises(ProcessLookupError):  # the step's shell is gone, and with it what it started
                    os.kill(pid, 0)
                self.assertEqual(((self.top / "out.txt").read_text(), (self.top / "out.txt").stat().st_mtime_ns),
                                 ("the author's own", THEN))
                (self.top / "pid.txt").unlink()

    def test_of_the_files_a_step_writes_the_list_names_some_and_the_line_counts_the_others(self):
        names = ["out/%02d.txt" % number for number in range(product_steps.MAX_NAMED + 5)]
        (self.top / "out").mkdir()
        rows = self.hand([step(0, [], writes=names, runs=[run(["sh", "-c", "for n in 00 01 02; do echo x > out/$n.txt; done"])])])
        self.assertEqual((rows[0]["recorded"]["writes"], rows[0]["recorded"]["writes_more"]), (names[:product_steps.MAX_NAMED], 5))
        status, printed, _ = self.command()
        self.assertEqual(status, 1)  # of those it names, the step did not write all
        self.assertIn("and did not write out/03.txt, out/04.txt", printed)
        rows = self.hand([step(0, [], writes=names, runs=[
            run(["sh", "-c", "for n in %s; do echo x > $n; done" % " ".join(names[:product_steps.MAX_NAMED])])])])
        status, printed, _ = self.command()
        self.assertEqual(status, 0, printed)
        self.assertRegex(printed.splitlines()[0], r"^step 0: ran \(exit 0; %s; 5 more of the files it writes were not looked "
                                                  r"for\)$" % TOOK)
        # A file the step also read, and one a later step wrote last, are not the step's to be held to.
        reads = step(0, ["true"], reads=["table.bin"], writes=["table.bin", "late.txt"])
        later = step(1, [], writes=["late.txt"], runs=[run(["sh", "-c", "echo late > late.txt"])])
        rows = self.hand([reads, later])
        self.assertEqual([row["recorded"]["writes"] for row in rows], [[], ["late.txt"]])
        self.assertEqual(self.command()[0], 0)


class TextTests(unittest.TestCase):
    """What every author of a product job is told of the command."""

    def test_every_author_is_told_the_command_and_what_a_loop_or_a_pipe_of_its_own_hides(self):
        self.assertEqual(rewrite.replay_command("/python"), COMMAND)
        for visual in (False, True):
            with self.subTest(visual=visual):
                told = rewrite.product_running("/python", visual=visual)
                # A paragraph of its own, between what the feedback's list holds and how the author compares.
                self.assertIn("the declared commands are then what you run.\n" + PARAGRAPH % COMMAND + "\n", told)
                self.assertLess(told.index(LOOP), told.index("A recorded command may read what a program of another unit writes"))
                prompt = rewrite.author_prompt(*authors.WHERE, visual=visual, **authors.MORE)
                self.assertEqual([prompt.count(text) for text in (RUN % COMMAND, LINES, LOOP, BUILT, KEPT, NAMES)], [1] * 6)
        # The line is one the command line takes, with the numbers of steps behind it.
        parser = cli._parser()
        args = parser.parse_args(shlex.split(COMMAND)[4:] + ["4", "2", "--timeout", "90"])
        self.assertEqual((args.command, args.steps, args.timeout, args.json), ("product-replay", [4, 2], 90.0, False))
        # The statuses the text gives are the command's (CommandTests), and the guide says the same of it.
        guide = " ".join((Path(__file__).resolve().parents[1] / "docs" / "product-mode.md").read_text().split())
        self.assertIn("`nanolize product-replay [STEP ...]`", guide)
        self.assertIn("ends with status 1 where a step did not run (2 for an error of its own)", guide)


@unittest.skipIf(shutil.which("strace") is None, "the job's freeze records the render by a trace")
class JobTests(film.FilmJob):
    """The command on what a real job of the sample film hands a call."""

    def test_the_step_a_real_job_hands_a_call_runs_in_a_copy_of_its_workspace_and_a_scene_that_fails_is_named(self):
        self.frozen({})
        self.call("run_agent", role="implement", capabilities=["unit-scene-a"])
        feedback = self.seen("unit-scene-a", "implement", 1)
        rows = feedback["product"]["replay"]
        # The unit's list: the step that runs its program, the scene with its encoder behind a pipe.
        self.assertEqual([len(row["commands"]) for row in rows], [2], rows)
        number, record = rows[0]["step"], rows[0].get("recorded")
        self.assertTrue(record, rows)
        self.assertEqual((record.get("under"), record["writes"]), (["command", "film-small"], ["out/a.mp4"]), record)
        self.assertIn({"kind": "pipe"}, record["channels"])
        self.assertEqual([one["exit"] for one in record["runs"]], [0, 0])
        # No value of a variable but a path of the tree is in the list.
        for one in record["runs"]:
            self.assertLessEqual(set(one["env"]), {"set", "unset", "untold", "untold_more"})
            for value in one["env"]["set"].values():
                self.assertTrue(value == product_trace.ROOT or value.startswith(product_trace.ROOT + "/"), value)
        # A copy of the call's workspace with the feedback the call was given, as an author stands in it.
        top = self.base / "copy"
        shutil.copytree(self.directory / "authoring", top, symlinks=True)
        self.assertTrue((top / rewrite.CONTROL / "contract.json").is_file())
        (top / rewrite.CONTROL / "feedback.json").write_text(json.dumps(feedback))
        words = shlex.split(rewrite.replay_command())

        def replay():
            done = subprocess.run(words, cwd=top, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=600)
            return done.returncode, done.stdout.splitlines(), done.stdout + done.stderr
        # Nothing is built yet: the step is not run, and the line says what to do.
        status, lines, all_of_it = replay()
        self.assertEqual((status, lines), (1, [
            "step %d: not run (its program is not here: build it first, by the contract's build steps or as the project's "
            "launcher does)" % number, "0 of 1 steps ran as the original's did"]), all_of_it)
        # Built as the project's launcher does (render.sh: the two folders, the compiler's line), the step runs.
        for name in ("build", "out"):
            (top / name).mkdir(exist_ok=True)
        subprocess.run(["cc", "-O2", "-o", "build/scene_a", "src/scene_a.c", "-lm"], cwd=top, check=True, timeout=300)
        status, lines, all_of_it = replay()
        self.assertEqual((status, len(lines), lines[-1]), (0, 2, "1 of 1 steps ran as the original's did"), all_of_it)
        self.assertRegex(lines[0], r"^step %d: ran \(exit 0, exit 0; %s\)" % (number, TOOK))
        made = (top / "out" / "a.mp4").read_bytes()
        self.assertTrue(made)
        # Again over the film it made itself: the step writes it again.
        status, lines, all_of_it = replay()
        self.assertEqual((status, (top / "out" / "a.mp4").read_bytes() == made), (0, True), all_of_it)
        # A scene program that fails after two pictures, into an encoder that ends well with what it was given.
        (top / "build" / "scene_a").write_text("#!/bin/sh\nhead -c 3072 /dev/zero\necho 'scene_a: no such shot' >&2\nexit 3\n")
        status, lines, all_of_it = replay()
        self.assertEqual((status, len(lines), lines[-1]), (1, 3, "0 of 1 steps ran as the original's did"), all_of_it)
        self.assertRegex(lines[0], r"^step %d: failed \(exit 3, exit 0, where the original's ended with exit 0, exit 0; %s\)"
                         % (number, TOOK))
        self.assertEqual(lines[1], "    scene_a: no such shot")
        # The same two commands in a pipe of the author's own, as the list gives them: the shell says success.
        own = subprocess.run(["sh", "-c", " | ".join(shlex.join(command) for command in rows[0]["commands"])],
                             cwd=top / rows[0]["cwd"], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=600)
        self.assertEqual(own.returncode, 0, own.stdout + own.stderr)


if __name__ == "__main__":
    unittest.main()
