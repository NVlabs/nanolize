# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A product job runs no more of its authors' renders at once than the memory of its machine holds.

Every author of a product job renders the product itself, before its change and after each, and the authors
of one group do so on one machine, in the memory of the job's own process. A real run of a heavy shot (one
render: four processes of about 5 GiB each) came to 145.8 GiB of its 160 with four authors at work, two of
which ran two renders beside each other, and another run was ended for its memory. Reaching that memory ends
the whole job. Three things keep a job from it, and each is held here:

- the freeze MEASURES what one render holds: the launcher of a render's step says the most its processes held
  together at one look, the render's record carries it, and the sealed contract keeps the largest of the
  renders of the original for each command (``memory_peak_mb``);
- a group of authors is no wider than the renders the memory holds less one that is kept spare
  (job_tools.product_steps.authors_fit, with one margin and one reserve), one at least, and its event, its
  result, its workspaces' records and the run page say when memory narrowed it; a job without the measure runs
  as it always did;
- the authors' text says that other authors work on the same machine and that a render is run one at a time.
"""
import json
import os
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import product_film as film
import test_product_runs as rendering
from nanolize import pair, product_space, prompts, rewrite, verification
from nanolize import product_runs as runs
from nanolize import run_dashboard as page
from nanolize.job_tools import product as reference
from nanolize.job_tools import product_steps, read_state, workspaces

GIB = 1024
# One render of the heavy shot of the real run: four processes of about 5.2 GiB each, in MiB.
HEAVY = 21300
# Two processes of 60 MiB each that are there together for a while, as a shell line that then renders the film.
HOLD = (sys.executable + " -c 'import os, time\nchild = os.fork()\nheld = bytearray(60 * 1024 * 1024)\n"
        "for index in range(0, len(held), 4096):\n    held[index] = 1\ntime.sleep(1.5)\n"
        "os.waitpid(child, 0) if child else os._exit(0)\n' && ./render.sh")


def contract(hidden=None, probes=(), **peaks):
    """A sealed product contract whose commands hold ``peaks`` ({command: MiB, or None for one without the measure});
    ``probes``: the commands of the tier probe (every other is of the tier full)."""
    return {"commands": {name.replace("_", "-"): {"tier": "probe" if name in probes else "full",
                                                  "reference": {"renders": 2, "seconds": 9.5, "cpus": 4,
                                                                **({"memory_peak_mb": peak} if peak is not None else {})}}
                         for name, peak in peaks.items()},
            **({"hidden": {"commands": {"hidden-1": {"reference": {"renders": 2, "memory_peak_mb": hidden}}}}} if hidden else {})}


class MeasureTests(rendering.Rendering):
    """What a render's record says of the memory its run held (product_runs, verification, step_launcher)."""

    def record(self, line, seconds):
        with patch.object(verification, "WATCH_SECONDS", seconds):
            _, answer = self.render(rendering.block(rendering.shell(line, output=rendering.FILM, timeout=120)))
        return answer["commands"]["made"]

    def test_a_render_s_record_says_what_its_processes_held_together_also_inside_the_sandbox(self):
        record = self.record(HOLD, 0.2)
        # Two processes of 60 MiB: more than either holds, and what a machine that runs such renders beside
        # each other has to hold for one of them. The command ran in the sandbox, as every render does.
        self.assertEqual(record["status"], "rendered", record)
        self.assertTrue(120 <= record[runs.MEMORY_PEAK] < 600, record[runs.MEMORY_PEAK])
        self.assertEqual(runs.MEMORY_PEAK, "memory_peak_mb")

    def test_a_render_that_no_look_found_says_nothing_and_one_that_did_not_pass_says_what_was_seen(self):
        # The launcher's first look comes after the command has ended: no figure, and no 0 in its place.
        self.assertNotIn(runs.MEMORY_PEAK, self.record("./render.sh", 600))
        # A render that failed after it held its memory: the record of a run that did not pass says it too
        # (what is planned by is the reference's, which is of renders that passed).
        failed = self.record(HOLD.replace("&& ./render.sh", "&& exit 3"), 0.2)
        self.assertEqual((failed["status"], failed[runs.MEMORY_PEAK] >= 120), ("failed", True), failed)


class ReferenceTests(unittest.TestCase):
    """What the sealed contract keeps of the renders' memory (job_tools.product._held_most)."""

    def renders(self, *peaks):
        return {str(number): {"commands": {"film": {"status": "rendered", **({"memory_peak_mb": peak} if peak is not None else {})}}}
                for number, peak in enumerate(peaks, 1)}

    def test_the_reference_keeps_the_largest_of_the_renders_of_the_original(self):
        # A render that was looked at before its largest moment must not make the figure smaller.
        self.assertEqual(reference._held_most(self.renders(900, 1200), ["1", "2"], "film"), {"memory_peak_mb": 1200})
        self.assertEqual(reference._held_most(self.renders(1200, 900, 1100), ["1", "2", "3"], "film"), {"memory_peak_mb": 1200})
        # Only the renders the reference is made of are read.
        self.assertEqual(reference._held_most(self.renders(900, 800, 5000), ["1", "2"], "film"), {"memory_peak_mb": 900})
        # A render without the figure says nothing against the others; no render with one leaves no key at all.
        self.assertEqual(reference._held_most(self.renders(None, 700), ["1", "2"], "film"), {"memory_peak_mb": 700})
        for none in (self.renders(None, None), self.renders(0, True), self.renders("900", 12.5)):
            self.assertEqual(reference._held_most(none, ["1", "2"], "film"), {})

    def test_a_hidden_command_s_reference_keeps_no_figure_of_its_render(self):
        # What a hidden value's render held could tell one value of the space from another: its reference keeps
        # the digests a candidate is held to and nothing else (product_space.kept).
        built = {"id": "hidden-1", "outputs": ["out/film-640.mp4"]}
        kept = product_space.kept({"renders": 2, "seconds": 3.0, "cpus": 2, "memory_peak_mb": 4000,
                                   "outputs": {"out/film-640.mp4": {"digest": "d", "sha256": ["a", "a"]}}}, built)
        self.assertEqual(set(kept), {"renders", "outputs"})


class FitTests(unittest.TestCase):
    """How many authors' renders the memory holds (job_tools.product_steps.authors_fit)."""

    def fit(self, sealed, memory):
        return product_steps.authors_fit(sealed, memory)

    def test_the_three_numbers_a_group_is_planned_by(self):
        # A change of one is a change of how near a job goes to its memory: decided, not drifted into.
        self.assertEqual((product_steps.RENDERS_SHARE, product_steps.RENDER_MARGIN, product_steps.SPARE_RENDERS), (0.9, 1.25, 1))

    def test_the_renders_that_fit_are_counted_with_the_margin_in_the_share_of_the_memory_less_a_spare_one(self):
        # The heavy shot in the 160 GiB of the real run: an author is planned as a quarter more than one render
        # held, in nine tenths of the memory. That holds five; one is kept spare, for an author that runs a second
        # render all the same; so the four authors of a group all work.
        found = self.fit(contract(film=HEAVY), 160)
        self.assertEqual(found, {"fit": 4, "holds": 5, "spare": 1, "command": "film", "render_mb": HEAVY, "planned_mb": 26625,
                                 "memory_mb": 160 * GIB, "renders_mb": 147456})
        # The same shot in less memory: two authors in 96 GiB, one in 64, and none as it is planned in 32 (which
        # holds the one render that would be the spare) and in 24 (which holds not one).
        self.assertEqual([(found["fit"], found["holds"]) for found in (self.fit(contract(film=HEAVY), memory) for memory in (96, 64, 32, 24))],
                         [(2, 3), (1, 2), (0, 1), (0, 0)])
        # A light render fits many times: memory then narrows nothing.
        self.assertEqual(self.fit(contract(film=300), 16)["fit"], 38)
        # The sum can be done again from what is said: what the renders' share holds of the planned size, less the spare.
        for memory in (160, 96, 64, 32, 24, 7.5):
            found = self.fit(contract(film=HEAVY), memory)
            self.assertEqual((found["holds"], found["fit"]), (found["renders_mb"] // found["planned_mb"],
                                                              max(0, found["holds"] - found["spare"])), found)

    def test_at_the_boundary_one_megabyte_decides(self):
        # 100 GiB give the renders 92160 MiB, which is four times 23040: a render of 18432 MiB is planned as
        # exactly that, and four are held, three of them authors'.
        self.assertEqual(int(0.9 * 100 * 1024), 4 * 23040)
        exact = self.fit(contract(film=18432), 100)
        self.assertEqual((exact["planned_mb"], exact["renders_mb"], exact["holds"], exact["fit"]), (23040, 92160, 4, 3))
        # One megabyte more in the render (the planned size is rounded UP: 23041.25 is 23042) ...
        more = self.fit(contract(film=18433), 100)
        self.assertEqual((more["planned_mb"], more["holds"], more["fit"]), (23042, 3, 2))
        # ... or one megabyte less of memory (the room is rounded DOWN: 92159.1 is 92159) holds one render fewer.
        less = self.fit(contract(film=18432), 102399 / 1024)
        self.assertEqual((less["memory_mb"], less["renders_mb"], less["holds"], less["fit"]), (102399, 92159, 3, 2))
        # Never a render more than the numbers hold, and never fewer than none.
        self.assertEqual(self.fit(contract(film=1001), 2.0), {"fit": 0, "holds": 1, "spare": 1, "command": "film", "render_mb": 1001,
                                                             "planned_mb": 1252, "memory_mb": 2048, "renders_mb": 1843})
        self.assertEqual((self.fit(contract(film=HEAVY), 1)["fit"], self.fit(contract(film=HEAVY), 1)["holds"]), (0, 0))

    def test_the_declared_command_that_held_most_decides(self):
        # An author may render any declared command (four of eight authors of the real run rendered the full
        # film), so the largest plans the group, whichever tier it is; of two alike the first by name.
        found = self.fit(contract(film=HEAVY, film_small=9000), 160)
        self.assertEqual((found["command"], found["render_mb"]), ("film", HEAVY))
        self.assertEqual(self.fit(contract(film=9000, film_small=HEAVY), 160)["command"], "film-small")
        self.assertEqual(self.fit(contract(b=500, a=500), 16)["command"], "a")
        # The quick command of a job (the tier probe) is a declared command like the film: where its render held
        # most it decides, and where the film's did, the film's.
        probe = self.fit(contract(probes=("film_small",), film=9000, film_small=HEAVY), 160)
        self.assertEqual((probe["command"], probe["render_mb"]), ("film-small", HEAVY))
        self.assertEqual(self.fit(contract(probes=("film_small",), film=HEAVY, film_small=9000), 160)["command"], "film")
        self.assertEqual(self.fit(contract(probes=("film",), film=HEAVY), 160)["render_mb"], HEAVY)  # a job of probes alone
        # A command without the measure says nothing against the others.
        self.assertEqual(self.fit(contract(film=None, film_small=9000), 160)["command"], "film-small")
        # A hidden value's render is no command an author can start: its figure, were there one, is not read.
        self.assertEqual(self.fit(contract(film=300, hidden=HEAVY), 160)["render_mb"], 300)

    def test_nothing_is_said_where_the_measure_or_the_memory_is_not_known(self):
        # A job frozen without the measure (an older job, renders too short to be looked at) ...
        for sealed in (contract(film=None), contract(), {}, None, {"commands": {"film": {"tier": "full", "reference": {}}}},
                       {"commands": {"film": {"tier": "full", "reference": None}}}, {"commands": ["film"]},
                       contract(film=0), contract(film=-5), contract(film=True), contract(film=12.5), contract(film="900")):
            with self.subTest(sealed=sealed):
                self.assertIsNone(self.fit(sealed, 160))
        # ... and a process whose memory cannot be read.
        for memory in (0, -1, float("nan"), float("inf"), "160", True):
            with self.subTest(memory=memory):
                self.assertIsNone(self.fit(contract(film=HEAVY), memory))

    def test_the_memory_is_this_process_s_read_when_the_group_starts(self):
        with patch.object(pair, "memory_gb", lambda: 96.0):
            self.assertEqual(product_steps.authors_fit(contract(film=HEAVY))["fit"], 2)
        with patch.object(pair, "memory_gb", lambda: None):
            self.assertIsNone(product_steps.authors_fit(contract(film=HEAVY)))

    def test_a_scheduler_s_grant_is_read_only_as_a_control_group_s_limit(self):
        # What the guide says is read is what a job's worker reads. A worker keeps of a batch's environment
        # neither the node's name nor the memory the scheduler granted (execution.SYSTEM_ENV), so the reading
        # that counts a grant by those variables (pair.memory_gb) never counts one in a worker. Where the
        # scheduler sets a control group, the group's limit says the grant; where it sets none, a worker reads
        # the machine's whole memory. Whoever makes the grant reach a worker changes this test and the sentences
        # that say so (docs/product-mode.md, the comment above RENDERS_SHARE).
        from nanolize import execution
        batch = {"SLURMD_NODENAME": "node-1", "SLURM_JOB_ID": "7", "SLURM_MEM_PER_NODE": "2048", "SLURM_MEM_PER_CPU": "512",
                 "SLURM_CPUS_ON_NODE": "4", "PATH": os.environ.get("PATH", "")}
        with patch.dict(os.environ, batch, clear=True):
            worker = execution._worker_environment()
        self.assertEqual(worker.get("SLURM_JOB_ID"), "7")
        self.assertEqual({"SLURMD_NODENAME", "SLURM_MEM_PER_NODE", "SLURM_MEM_PER_CPU", "SLURM_CPUS_ON_NODE"} & set(worker), set())
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            (base / "sys" / "batch").mkdir(parents=True)
            (base / "meminfo").write_text("MemTotal:       %d kB\n" % (255 * 2 ** 20))
            (base / "sys" / "memory.max").write_text("max\n")
            (base / "sys" / "batch" / "memory.max").write_text(str(2 * 2 ** 30) + "\n")

            def read(own, environ):
                (base / "own").write_text(own)
                return pair.memory_gb(base / "meminfo", base / "sys" / "memory.max", base / "own", environ)

            # No control group for the batch: its own environment says 2 GiB, a worker's the machine's 255, and
            # a render of 21 GiB is then planned eight times into what the batch was given a tenth of one of.
            self.assertEqual((read("0::/\n", batch), read("0::/\n", worker)), (2.0, 255.0))
            self.assertEqual([self.fit(contract(film=HEAVY), memory)["holds"] for memory in (2.0, 255.0)], [0, 8])
            # A control group with the grant: a worker reads it as the batch does.
            self.assertEqual((read("0::/batch\n", batch), read("0::/batch\n", worker)), (2.0, 2.0))


class AtOnceTests(unittest.TestCase):
    """The width of a group of a product job's authors (job_tools.product_steps.authors_at_once)."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.job = Path(temporary.name)

    def at_once(self, width, memory, sealed=None, product=True):
        if sealed is not None:
            (self.job / "product").mkdir(exist_ok=True)
            (self.job / "product" / "contract.json").write_text(json.dumps(sealed))
        context = types.SimpleNamespace(config={"product": {"kind": "video"}} if product else {"strategy": {"name": "controller"}},
                                        job_dir=self.job)
        with patch.object(pair, "memory_gb", lambda: memory):
            return product_steps.authors_at_once(context, width)

    def test_a_group_is_no_wider_than_the_renders_that_fit_and_one_at_least(self):
        heavy = contract(film=HEAVY)
        self.assertEqual(self.at_once(4, 160, heavy), (4, None))  # five are held, one spare: the settings' four stay
        self.assertEqual(self.at_once(8, 160, heavy)[0], 4)       # the parallel mode's eight do not
        width, said = self.at_once(4, 96, heavy)
        self.assertEqual((width, said), (2, {"asked": 4, "fit": 2, "holds": 3, "spare": 1, "command": "film", "render_mb": HEAVY,
                                             "planned_mb": 26625, "memory_mb": 96 * GIB, "renders_mb": 88473}))
        self.assertEqual(self.at_once(4, 64, heavy)[0], 1)
        # No author's render fits as it is planned: the job still works, one author at a time, and says so.
        for memory, holds in ((32, 1), (24, 0)):
            width, said = self.at_once(4, memory, heavy)
            self.assertEqual((width, said["fit"], said["holds"], said["asked"]), (1, 0, holds, 4))
        # A group that is as narrow as the fit already is not narrowed, and says nothing.
        self.assertEqual(self.at_once(2, 96, heavy), (2, None))
        self.assertEqual(self.at_once(1, 24, heavy), (1, None))

    def test_a_job_without_the_measure_and_a_job_that_is_no_product_job_run_as_they_did(self):
        self.assertEqual(self.at_once(4, 24), (4, None))                        # no contract yet
        self.assertEqual(self.at_once(4, 24, contract(film=None)), (4, None))  # frozen without the measure
        self.assertEqual(self.at_once(4, None, contract(film=HEAVY)), (4, None))  # memory that cannot be read
        # Another job's group is its settings' whatever lies in its directory: its authors render nothing.
        self.assertEqual(self.at_once(4, 24, contract(film=HEAVY), product=False), (4, None))

    def test_the_event_names_the_numbers_the_width_comes_from(self):
        # Whoever reads "2 at a time" can do the sum again: 88473 // 26625 is 3, and one of the three is spare.
        _, said = self.at_once(4, 96, contract(film=HEAVY))
        self.assertEqual(product_steps.narrowed_words(said),
                         " Memory narrowed it from 4: one render of the product (film) held 21300 MiB when the reference was "
                         "made (its processes' own figures added up, which is too much where they share memory) and an author "
                         "is planned as 26625 MiB; 88473 MiB of the 98304 MiB this process may use are for the authors' "
                         "renders, which holds 3 such renders, 1 of them kept spare for an author that runs a second one.")
        # Memory that holds the spare render alone, and memory that holds not one.
        _, one = self.at_once(4, 32, contract(film=HEAVY))
        self.assertTrue(product_steps.narrowed_words(one).endswith(
            "29491 MiB of the 32768 MiB this process may use are for the authors' renders, which holds 1 such render and none "
            "beyond the 1 kept spare: one author works at a time all the same."), product_steps.narrowed_words(one))
        _, none = self.at_once(4, 24, contract(film=HEAVY))
        self.assertTrue(product_steps.narrowed_words(none).endswith(
            "22118 MiB of the 24576 MiB this process may use are for the authors' renders, which holds not one such render: "
            "one author works at a time all the same."), product_steps.narrowed_words(none))
        # Were more than one render kept spare, the words would count what is held all the same.
        with patch.object(product_steps, "SPARE_RENDERS", 2):
            width, two = self.at_once(4, 64, contract(film=HEAVY))
        self.assertEqual((width, two["holds"], two["fit"]), (1, 2, 0))
        self.assertTrue(product_steps.narrowed_words(two).endswith(
            "which holds 2 such renders and none beyond the 2 kept spare: one author works at a time all the same."),
            product_steps.narrowed_words(two))


class GroupTests(film.FilmJob):
    """A layer of units reduced at once in a real product job of the sample film, where memory decides its width."""

    SCRIPT = {"unit-scene-a": {"implement": ["header_a"]}, "unit-scene-b": {"implement": ["header_b"]},
              "unit-shared": {"implement": ["ease"]}}

    def group(self, memory, peak=HEAVY):
        """The three units' group with ``memory`` GiB for this process and a reference whose renders held ``peak``
        MiB (None: the job's own contract, as its freeze wrote it): (the result, the most authors that worked
        at one moment)."""
        sealed = reference.contract(self.directory)
        for entry in sealed["commands"].values() if peak is not None else ():
            entry["reference"]["memory_peak_mb"] = peak
        real, lock, at_work, most = workspaces._author, threading.Lock(), [0], [0]

        def author(*arguments, **more):
            with lock:
                at_work[0] += 1
                most[0] = max(most[0], at_work[0])
            try:
                time.sleep(0.3)  # long enough for every author the pool lets start to be at work with it
                return real(*arguments, **more)
            finally:
                with lock:
                    at_work[0] -= 1

        # (No ``peak``: nothing stands between the group and the contract's file, as the freeze wrote it.)
        with patch.object(pair, "memory_gb", lambda: memory), patch.object(workspaces, "_author", author), \
                patch.object(reference, "contract", (lambda job_dir: sealed) if peak is not None else reference.contract):
            merged = self.call("run_parallel_agents", group="split", reason="One layer of units", requests=[
                {"role": "implement", "capabilities": [unit]} for unit in self.SCRIPT])
        return merged, most[0]

    def said(self):
        events = json.loads((self.directory / "public.json").read_text())["events"]
        return next((event["message"], event.get("codes")) for event in reversed(events) if event["phase"] == "workspace_agents")

    def records(self):
        found = [json.loads(path.read_text())["group"] for path in sorted((self.directory / "implementation-workspaces").glob("*/record.json"))]
        return sorted((group["request"], group.get("at_once")) for group in found)

    def test_a_group_runs_as_many_authors_at_once_as_renders_fit_and_says_so(self):
        self.frozen(self.SCRIPT)
        merged, most = self.group(96)
        self.assertEqual(merged["outcome"], "done", merged)
        # Two of the three worked at a time, and no moment had three.
        self.assertEqual(most, 2)
        self.assertEqual(merged["memory"], {"at_once": 2, "asked": 3, "fit": 2, "holds": 3, "spare": 1,
                                            "command": merged["memory"]["command"], "render_mb": HEAVY, "planned_mb": 26625,
                                            "memory_mb": 96 * GIB, "renders_mb": 88473})
        message, codes = self.said()
        self.assertEqual(codes, [product_steps.NARROWED])
        self.assertIn("A parallel group (split) of 3 author sessions in implementation workspaces, 2 at a time. Memory narrowed "
                      "it from 3: one render of the product (", message)
        self.assertTrue(message.endswith("which holds 3 such renders, 1 of them kept spare for an author that runs a second one."),
                        message)
        # Every workspace of the group says how many run at once, from before its author starts: what the run page
        # reads while the group has no result.
        self.assertEqual(self.records(), [(1, 2), (2, 2), (3, 2)])
        # The run page: the group's own line of the job's history, while it ran (no result yet) and once it ended.
        line = next(op for op in read_state(self.config).history if op.get("tool") == "run_parallel_agents")
        for shown in ({**line, "status": "running", "result": {}}, line):
            [found] = page._groups(self.directory, self.config, [shown], [], None)
            self.assertEqual(found["width"], 2, shown["status"])

    def test_memory_that_holds_no_render_leaves_one_author_at_a_time(self):
        self.frozen(self.SCRIPT)
        merged, most = self.group(24)
        self.assertEqual((merged["outcome"], most, merged["memory"]["at_once"], merged["memory"]["fit"]), ("done", 1, 1, 0), merged)
        self.assertIn("which holds not one such render: one author works at a time all the same.", self.said()[0])

    def test_memory_that_holds_every_author_s_render_narrows_nothing_and_says_nothing(self):
        self.frozen(self.SCRIPT)
        merged, most = self.group(160)
        self.assertEqual((merged["outcome"], most, "memory" in merged), ("done", 3, False), merged)
        self.assertEqual(self.said(), ("A parallel group (split) of 3 author sessions in implementation workspaces, 3 at a time.", None))
        self.assertEqual(self.records(), [(1, None), (2, None), (3, None)])

    def test_a_job_frozen_without_the_measure_runs_as_it_always_did(self):
        self.frozen(self.SCRIPT)
        sealed = reference.contract(self.directory)
        for entry in sealed["commands"].values():
            entry["reference"].pop("memory_peak_mb", None)
        with patch.object(reference, "contract", lambda job_dir: sealed):
            merged, most = self.group(1, peak=None)  # a gigabyte of memory, and nothing known of a render
        self.assertEqual((merged["outcome"], most, "memory" in merged), ("done", 3, False), merged)
        self.assertEqual(self.said()[1], None)

    def test_the_freeze_keeps_what_the_renders_of_the_original_held_in_the_sealed_contract(self):
        # The launcher looks often enough to see the sample's short renders at work.
        with patch.object(verification, "WATCH_SECONDS", 0.02):
            self.frozen(self.SCRIPT)
        sealed = reference.contract(self.directory)
        peaks = {name: entry["reference"].get("memory_peak_mb") for name, entry in sealed["commands"].items()}
        self.assertTrue(peaks and all(type(peak) is int and 0 < peak < 4000 for peak in peaks.values()), peaks)
        # The sealed contract is what the group reads: with a memory smaller than one such render, one at a time.
        self.assertEqual(product_steps.authors_fit(sealed, max(peaks.values()) / 1024)["fit"], 0)
        # A group on the figure the freeze sealed, read from the contract's file: memory that holds three such
        # renders as they are planned runs two of the three authors at a time.
        most = max(peaks.values())
        memory = (3 * -(-5 * most // 4) + 1) / 0.9 / 1024
        self.assertEqual(product_steps.authors_fit(sealed, memory)["holds"], 3)
        merged, at_work = self.group(memory, peak=None)
        self.assertEqual((merged["outcome"], at_work, merged["memory"]["at_once"], merged["memory"]["render_mb"]),
                         ("done", 2, 2, most), merged)
        # Nothing an author reads holds the figure: not its contract, not its feedback.
        for directory in (self.directory / "implementation-workspaces").glob("*/authoring"):
            for path in directory.rglob("*.json"):
                self.assertNotIn("memory_peak_mb", path.read_text(), path)


class PageTests(unittest.TestCase):
    """How many authors of a group the run page says ran at once (run_dashboard._groups)."""

    CONFIG = {"strategy": {"name": "product"}}

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.job = Path(temporary.name)

    def workspace(self, request, operation="op-3", **group):
        directory = self.job / "implementation-workspaces" / ("workspace-%012d" % (request + (100 if operation != "op-3" else 0)))
        directory.mkdir(parents=True)
        (directory / "record.json").write_text(json.dumps({
            "id": directory.name, "start": "empty", "calls": [],
            "group": {"operation": operation, "kind": "split", "request": request, **group}}))

    def width(self, status="running", result=None):
        op = {"tool": "run_parallel_agents", "status": status, "outcome": status, "id": "op-3", "seq": 3, "result": result or {},
              "params": {"group": "split", "reason": "One layer", "requests": [{"role": "implement"}] * 6},
              "started_at": "2026-12-16T04:00:00+00:00"}
        [group] = page._groups(self.job, self.CONFIG, [op], [], None)
        return group["width"]

    def test_a_running_group_shows_the_width_its_workspaces_records_name(self):
        self.assertEqual(self.width(), 4)  # nothing made yet: the settings' four
        for request in (1, 2, 3):
            self.workspace(request, at_once=2)
        self.workspace(1, operation="op-9", at_once=1)  # another group's
        self.assertEqual(self.width(), 2)

    def test_a_group_that_memory_did_not_narrow_shows_its_settings_width(self):
        for request in (1, 2, 3):
            self.workspace(request)
        self.assertEqual(self.width(), 4)
        # What is no number of authors is not shown as one.
        for strange in (0, -1, 21, 2.5, "2", True, None, float("inf")):
            with self.subTest(strange=strange):
                self.assertEqual(self.width("ok", {"requests": [], "memory": {"at_once": strange}}), 4)

    def test_an_ended_group_shows_what_its_result_says(self):
        self.assertEqual(self.width("ok", {"requests": [], "memory": {"at_once": 3, "asked": 4, "fit": 3}}), 3)
        self.assertEqual(self.width("ok", {"requests": []}), 4)


class TextTests(unittest.TestCase):
    """What an author of a product job is told of the other authors and of its renders (author.product.running)."""

    def test_every_author_is_told_that_others_render_on_the_machine_and_to_run_one_render_at_a_time(self):
        for visual in (False, True):
            with self.subTest(visual=visual):
                told = rewrite.product_running("/usr/bin/python3", visual=visual)
                # Who else is there. True for every kind of author: a session has a process space of its own only
                # where the machine and the author's program give it one (a Codex author of a product job has none).
                self.assertIn("Other authors of this job may build and render on this machine while you do, each in a workspace "
                              "of its own: whether or not you can see their processes, all of you share the machine's memory.", told)
                self.assertNotIn("you cannot see", told)
                # The rule, with the two cases the authors of the real run fell into: the unchanged files beside
                # the change, and two beside each other to save the wait.
                self.assertIn("So run one render at a time: wait until a render has ended before you start the next, also where "
                              "one is of the files as you found them and the other of your change, and never run two beside each "
                              "other to save waiting.", told)
                # Why: what a second render costs, and that the memory is the job's and not the render's.
                self.assertIn("A render can take longer here than alone, because the machine is shared; a second one beside it "
                              "makes both slower, and a machine that runs out of memory ends the whole job, not one render.", told)
                # An author that sees the others' renders must not end them with its own: by the process id, or by
                # its own tool for a command in the background (which ends the whole of that command).
                self.assertIn("Stop only what you started, by its own process id or with your own tool for a command that went "
                              "on in the background, never by name or pattern (no pkill, no killall): a process you did not "
                              "start may be another author's render.", told)
                # A render is seldom one process: one that was stopped by its command's id alone can leave workers
                # that hold its memory, and the next render would then run beside them.
                self.assertIn("A render may be several processes: when you stop one, stop the processes it started too, and "
                              "see that all of them have ended before you start the next render.", told)
                # It stands after what the author runs and before what it leaves, once.
                self.assertTrue(told.index("run what it needs first.") < told.index("Other authors of this job")
                                < told.index("Stop only what you started") < told.index("A render may be several processes")
                                < told.index("Start nothing that goes on running after you finish."))
                self.assertEqual((told.count("run one render at a time"), told.count("Stop only what you started"),
                                  told.count("A render may be several processes")), (1, 1, 1))
        # The rule on stopping is in the words of the notice that the sessions of a local pair read
        # (shared.other_processes), which no session of a product job is given: a change of one is a reason to
        # read the other.
        notice = prompts.text("shared.other_processes")
        for words in ("stop only what you started, by its own process id", "(no pkill, no killall)", "by name or pattern",
                      "that went on in the background", "your own tool for"):
            self.assertIn(words, notice)
            self.assertIn(words, told.lower())

    def test_what_an_author_checks_with_is_as_it_was(self):
        # The sentences on the other authors are the template's own: the two ways of comparing are untouched.
        for name in ("author.product.running.compare", "author.product.running.compare.visual"):
            self.assertNotIn("one render at a time", prompts.text(name) if "visual" not in name else
                             prompts.render(name, command="X"))
        self.assertIn("Before you change anything, build, run those commands and keep what they write.",
                      rewrite.product_running("/usr/bin/python3"))


class PagesTests(unittest.TestCase):
    """What the guide, the product skill and the list of events say of it is what the code does."""

    ROOT = Path(__file__).resolve().parents[1]

    def said(self, *parts):
        return " ".join(self.ROOT.joinpath(*parts).read_text(encoding="utf-8").split())

    def test_the_guide_gives_the_three_numbers_the_code_plans_by_and_what_the_measure_does_not_see(self):
        guide = self.said("docs", "product-mode.md")
        section = guide[guide.index("**The authors' renders and the machine's memory.**"):guide.index("A render runs only inside the sandbox")]
        # The numbers are the code's: a change of one without the other fails here.
        self.assertEqual((product_steps.RENDER_MARGIN, product_steps.RENDERS_SHARE, product_steps.SPARE_RENDERS,
                          verification.WATCH_SECONDS), (1.25, 0.9, 1, 2.0))
        for words in ("an author is planned as 1.25 times the figure of the declared command that held most, in nine tenths of "
                      "that memory", "one of the renders that this holds is kept spare",
                      "where that leaves none, one author works at a time all the same",
                      "where two or more authors of a group each run a second render, the job can still run out of memory",
                      "the most megabytes its processes held together at one look, the looks two seconds apart",
                      "(`memory_peak_mb` in each command's `reference` of the sealed contract, the largest of the renders)",
                      "(`" + product_steps.NARROWED + "`)", "its result (`memory`) and the run page",
                      "others build and render on the machine, whether or not it can see their processes",
                      "to run one render at a time, to stop only what it started, by its own process id or its own tool for a "
                      "command in the background, and, because a render may be several processes, to see that all of one it "
                      "stopped have ended before it starts the next; nothing holds an author to that",
                      "or less where a control group the process is in has a limit, which is how a scheduler's grant for a "
                      "batch shows. A grant that a scheduler keeps without a control group is not seen: the job then plans by "
                      "the machine's whole memory.",
                      "Where that memory is a batch's, running out of it ends the job, not one render.",
                      "the flow view's row \"Groups of authors\" gives the settings' width all the same",
                      "An author that works alone (a layer of one unit, a repair) is not asked about: nothing is said where "
                      "its render does not fit.",
                      "What the measure does not see: what a render held between two looks, the pages of files the system keeps "
                      "for it, what it writes into a memory file system (`/dev/shm`; an author's session may have such a "
                      "`/tmp`, and what a render writes there is memory until it is removed), memory on a GPU, and the build "
                      "steps.",
                      "What it counts too large: memory that a render's processes share is counted for each of them, so a "
                      "render of forked workers reads larger than it is and its groups are narrower than they need be, never "
                      "wider.",
                      "What is not planned for: a render at another value of a space than the reference's, which may hold "
                      "more, and a machine with more processors than the reference's batch had, for a renderer that starts a "
                      "worker for each.",
                      "A job that was frozen before the measure existed, a system whose processes cannot be read and a render too "
                      "short to be looked at leave a group as wide as its settings say."):
            self.assertIn(words, section)
        # The worked example is what the code gives for a render of 21 GiB, and the widths are the settings'.
        self.assertIn("With a render of 21 GiB, 160 GiB hold five, so four authors work at a time; 96 GiB give two, 64 GiB one.",
                      section)
        found = [product_steps.authors_fit(contract(film=21 * GIB), memory) for memory in (160, 96, 64)]
        self.assertEqual([(entry["holds"], entry["fit"]) for entry in found], [(5, 4), (3, 2), (2, 1)])
        from nanolize import job_tools
        from nanolize.strategies import controller
        self.assertIn("the authors of one layer work at the same time (four, eight with `parallel=on`)", section)
        self.assertEqual((job_tools.LAYERS["max_agents"], controller.PARALLEL["max_agents"]), (4, 8))

    def test_the_skill_and_the_list_of_events_say_that_memory_can_narrow_a_group(self):
        self.assertIn("four author sessions at a time, eight with `on`, fewer where memory holds fewer renders.",
                      self.said("nanolize", "skills", "nanolize-product", "SKILL.md"))
        events = self.said("nanolize", "skills", "nanolize-run", "references", "events-and-results.md")
        row = next(line for line in self.ROOT.joinpath("nanolize", "skills", "nanolize-run", "references", "events-and-results.md")
                   .read_text(encoding="utf-8").splitlines() if line.startswith("| `" + product_steps.NARROWED + "` |"))
        self.assertEqual(row.count(" | "), 3)  # the code, when, what it says, what to do
        _, when, _, do = (cell.strip(" |") for cell in row.split(" | "))
        self.assertEqual(when, "a product job, when a group of its authors starts (`run_parallel_agents`) and its memory holds "
                               "fewer of their renders than the group would run at once")
        self.assertEqual(do, "Nothing while the job goes on: it is slower, not wrong. Tell the user how many authors the job "
                             "runs at a time and why; more memory for the job (a larger batch) lets a next run work wider.")
        # The fields of the result's ``memory`` are the ones the tool writes.
        found = product_steps.authors_fit(contract(film=HEAVY), 64)
        for field in ("at_once", "asked", *found):
            self.assertIn("`" + field + "`", row)
        for words in ("what an author is planned as (a quarter more)", "is for the authors' renders (nine tenths)",
                      "how many such renders that holds, and that one of them is kept spare",
                      "each process's own figure added up: too much where a render's processes share memory, so the group may "
                      "be narrower than it need be, never wider",
                      "no event is written for an author that works alone (a group of one, a layer of one unit, a repair), "
                      "also where the memory holds no render as it is planned",
                      "Where that leaves no author's render, one author works at a time all the same"):
            self.assertIn(words, events)


if __name__ == "__main__":
    unittest.main()
