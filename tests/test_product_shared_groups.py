# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The layer of repeated passages of a product job with several groups, on a real job of the sample film.

tests/test_product_shared.py holds the layer where the film gives one group, whose host is its first unit by
id and whose units own one file each. Here the film is given two more pairs of headers that repeat eight
one-line functions each, so that the real tools find three groups:

- passages-1, the helpers: ``src/extra_b.h`` of scene B and ``src/extra_s.h`` of the shared unit (which scene A
  reads). Scene B needs the shared unit by the plan, so the shared unit hosts the group, and it is the later
  of the two by id. Each of the two units owns files that are not the group's.
- passages-2, the seven lines the two scene programs repeat in their main loops; scene A hosts it.
- passages-3, the tones: ``src/tones_a.h`` and ``src/tones_b.h`` of the two scenes; scene A hosts it.

The author is the script of tests/product_film.py, with a few steps more (STEPS) for the files of this module.
"""
import hashlib
import json
import unittest
from unittest.mock import patch

import product_film as film
import test_next_candidates as candidates
from nanolize import product_drafts, product_passages, prompts
from nanolize import rewrite_stages as stages
from nanolize.job_tools import invoke, ledger, product_shared, product_steps

HELPERS = "".join("static inline double helper_%d(double value) { return value * %d.0 + 0.5; }\n" % (number, number)
                  for number in range(8))
TONES = "".join("static inline double tone_%d(double value) { return value * 0.5 + %d.0; }\n" % (number, number)
                for number in range(8))


def code(name, count):
    """``count`` one-line functions with names of their own: code that no other file holds, that is no table of
    data, and of which little compresses away (each name holds twelve bytes of a digest)."""
    def word(number):
        return "".join(chr(97 + int(digit, 16)) for digit in hashlib.sha256((name + str(number)).encode()).hexdigest()[:24])

    return "".join("static inline double %s_%s(double value) { return value + %d.0; }\n" % (name, word(number), number)
                   for number in range(count))


TAIL, MORE = code("only_b", 200), code("more", 200)  # each holds more than product_drafts.ALLOWANCE lets a unit gain
UNITS = [
    {"id": "product", "label": "The film", "parent": None, "required": True},
    {"id": "unit-shared", "label": "Shared", "parent": "product", "paths": ["src/common.h", "src/extra_s.h"]},
    {"id": "unit-driver", "label": "Driver", "parent": "product", "paths": ["render.sh", "tools/score.py"]},
    {"id": "unit-scene-a", "label": "Scene A", "parent": "product", "paths": ["src/scene_a.c", "src/tones_a.h"],
     "depends_on": ["unit-shared"]},
    {"id": "unit-scene-b", "label": "Scene B", "parent": "product",
     "paths": ["src/scene_b.c", "src/extra_b.h", "src/tones_b.h"], "depends_on": ["unit-shared"]}]
HELP, SCENES, TONE = ["src/extra_b.h", "src/extra_s.h"], ["src/scene_a.c", "src/scene_b.c"], ["src/tones_a.h", "src/tones_b.h"]
# The steps the scripted author knows beside product_film's (they continue its loop over the steps of a call):
# note:PATH adds a line of comment to a file, exec:PATH makes one executable, add:PATH writes a new one, tail moves
# the functions that scene B's header alone holds into the group's new file, grow:PATH adds MORE to a file.
STEPS = """    if step.startswith('note:'): (root / step[5:]).write_text((root / step[5:]).read_text() + '/* looked again */\\n')
    if step.startswith('exec:'): (root / step[5:]).chmod(0o755)
    if step.startswith('add:'): (root / step[4:]).write_text('/* a file of its own */\\n')
    if step == 'tail':
        mine = (root / 'src/extra_b.h').read_text().splitlines(keepends=True)
        (root / passages['file']).write_text((root / passages['file']).read_text() + ''.join(line for line in mine if 'only_b_' in line))
        (root / 'src/extra_b.h').write_text(''.join(line for line in mine if 'only_b_' not in line))
    if step.startswith('grow:'): (root / step[5:]).write_text((root / step[5:]).read_text() + GROWN)
""".replace("GROWN", repr(MORE))


class GroupTests(film.FilmJob):
    """The layer on a real product job of the sample film whose units repeat three groups of passages."""

    def setUp(self):
        super().setUp()
        for item in (patch.object(product_passages, "MIN_SAVES", 100),  # (the scenes' own group saves 173 characters)
                     patch.object(film, "FILM_UNITS", UNITS), patch.object(film, "AUTHOR", film.AUTHOR + STEPS)):
            item.start()
            self.addCleanup(item.stop)
        self.write("src/extra_s.h", "/* Helpers of the shared unit, which scene A reads. */\n" + HELPERS)
        self.write("src/extra_b.h", "/* Helpers of scene B. */\n" + HELPERS)
        for scene, helpers in (("a", "extra_s.h"), ("b", "extra_b.h")):
            self.write("src/tones_%s.h" % scene, "/* Tones of scene %s. */\n" % scene.upper() + TONES)
            film.sample.edit(self.root, "src/scene_%s.c" % scene, '#include "common.h"',
                             '#include "common.h"\n#include "%s"\n#include "tones_%s.h"' % (helpers, scene))
        self.commit("Two more pairs of files that repeat")

    def write(self, name, text):
        (self.root / name).write_text(text)

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)
        self.head = self.git("rev-parse", "HEAD")

    def record(self, candidate_id):
        return next(item for item in ledger.candidates(film.read_state(self.config)) if item["id"] == candidate_id)

    def rejection(self, saved):
        return candidates.read(self.directory / "attempts" / str(saved["attempt"]) / "rejection.json")

    def find(self):
        return self.call(product_shared.FIND, reason="The passages the units repeat")

    def settle(self):
        return self.call(product_shared.SETTLE, reason="The end of the layer")

    def author(self, **request):
        """One author call of the job's own workspace, and the save of what it left: the save's result."""
        called = self.call("run_agent", role="implement", **request)
        self.assertEqual(called["outcome"], "completed", called)
        return self.call("save_candidate", reason="What the call left", restore_drafts=True)

    def refused(self, saved, reason, paths):
        """The save ``saved`` was refused for ``reason`` alone, which names ``paths``."""
        self.assertEqual((saved["outcome"], saved.get("codes")), ("rejected", ["integration_rejected", reason]), saved)
        self.assertEqual(self.rejection(saved)["categories"], {reason: paths})

    def changed(self, candidate_id, since):
        """The paths at which the candidate ``candidate_id`` holds other text than the candidate ``since``."""
        held, before = self.files(candidate_id), self.files(since)
        return {name for name in {*held, *before} if held.get(name) != before.get(name)}

    def information(self, candidate_id, units, added=None):
        archive = self.directory / "candidates" / candidate_id
        return product_drafts.unit_information(archive, stages.generated_files(archive), units, added)

    def test_the_find_names_three_groups_and_the_unit_the_others_need_hosts_the_first(self):
        first = self.frozen({})
        found = self.find()
        self.assertEqual(found["outcome"], "done", found)
        self.assertEqual(found["groups"], [
            {"id": "passages-1", "host": "unit-shared", "units": ["unit-shared", "unit-scene-b"], "files": HELP,
             "file": "src/shared_1.h", "repeated": 976, "saves": 488},
            {"id": "passages-2", "host": "unit-scene-a", "units": ["unit-scene-a", "unit-scene-b"], "files": SCENES,
             "file": "src/shared_2.inc", "repeated": 346, "saves": 173},
            {"id": "passages-3", "host": "unit-scene-a", "units": ["unit-scene-a", "unit-scene-b"], "files": TONE,
             "file": "src/shared_3.h", "repeated": 944, "saves": 472}])
        self.assertEqual((found["candidate"], found["left_out"]), (first, 0))

    def test_groups_called_at_once_are_each_held_to_their_own_group_and_merged_into_one_candidate(self):
        first = self.frozen({"passages-1": {"implement": ["share"]}, "passages-2": {"implement": ["share parts_a"]},
                             "passages-3": {"implement": ["share"]}}, max_attempts=12)
        requests = [{"role": "implement", "capabilities": group["units"], "passages": group["id"]}
                    for group in self.find()["groups"]]
        # The three groups at once, although the owner's parallel mode is off: the layer is the order's own.
        merged = self.call("run_parallel_agents", group="split", reason="The groups of repeated passages", requests=requests)
        self.assertEqual(merged["outcome"], "partial", merged)
        one, two, three = merged["requests"]
        self.assertEqual([entry["status"] for entry in merged["requests"]], ["completed"] * 3)
        # The second group's author wrote a second new file: its request is not saved, and the two others are.
        self.assertIsNone(two["candidate_id"])
        self.assertIn(prompts.text("shared.rejection.product_outside_passages") + ": src/scene_a_parts.h", two["not_saved"])
        for entry, files, added in ((one, HELP, {"src/shared_1.h": "unit-shared"}),
                                    (three, TONE, {"src/shared_3.h": "unit-scene-a"})):
            self.assertIsNone(entry.get("not_saved"), entry)
            self.assertEqual(self.changed(entry["candidate_id"], first), {*files, *added})
            self.assertEqual(self.record(entry["candidate_id"])["made"]["product_added"], added)
        # One candidate holds both changes, each new file for its group's host, and renders the original's film.
        current = ledger.candidate(film.read_state(self.config))
        self.assertEqual(merged["candidate_id"], current)
        self.assertEqual(self.changed(current, first), {*HELP, *TONE, "src/shared_1.h", "src/shared_3.h"})
        self.assertEqual(self.record(current)["made"]["product_added"],
                         {"src/shared_1.h": "unit-shared", "src/shared_3.h": "unit-scene-a"})
        self.assertEqual(self.call("compare_product", tier="probe")["outcome"], "identical")
        # A request for a group the job did not find is refused, and no author of the call starts.
        calls = sorted(self.calls.iterdir())
        unknown = self.call("run_parallel_agents", group="split", reason="The groups of repeated passages",
                            requests=[requests[0], {**requests[2], "passages": "passages-9"}])
        self.assertEqual(unknown["outcome"], "blocked", unknown)
        self.assertIn("passages names no group of repeated passages", unknown["reason"])
        self.assertEqual(sorted(self.calls.iterdir()), calls)

    def test_a_group_hosted_by_its_later_unit_by_id_names_the_host_to_its_author_and_its_new_file_counts_for_the_host(self):
        self.frozen({"passages-1": {"implement": ["share"]}, "passages-3": {"implement": ["share"]},
                     "unit-scene-b": {"implement": ["note:src/shared_1.h"]},
                     "unit-shared": {"implement": ["note:src/shared_1.h"]}}, max_attempts=12)
        group = self.find()["groups"][0]
        named = sorted(group["units"])  # as a host of the job may name them: in the order of their ids
        self.assertEqual((group["host"], group["units"], named[0]), ("unit-shared", ["unit-shared", "unit-scene-b"], "unit-scene-b"))
        merged = self.call("run_parallel_agents", group="split", reason="Two groups of repeated passages", requests=[
            {"role": "implement", "capabilities": named, "passages": "passages-1"},
            {"role": "implement", "capabilities": ["unit-scene-a", "unit-scene-b"], "passages": "passages-3"}])
        self.assertEqual(merged["outcome"], "done", merged)
        # The call is for the group's two units, and its author is told which of them hosts the new file.
        told = self.seen("passages-1", "implement", 1)["product"]
        self.assertEqual((sorted(told["unit"]["ids"]), told["passages"]["unit"], told["passages"]["file"]),
                         (named, "unit-shared", "src/shared_1.h"))
        added ={"src/shared_1.h": "unit-shared", "src/shared_3.h": "unit-scene-a"}
        self.assertEqual(self.record(merged["candidate_id"])["made"]["product_added"], added)
        # A save by hand of the group's workspace reads the request as the journal has it, its units as they were
        # named: the new file is the host's all the same.
        by_hand = self.call("save_workspace_candidate", workspace_id=merged["requests"][0]["workspace_id"],
                            reason="The first group's workspace, once more")
        self.assertEqual(by_hand["outcome"], "saved", by_hand)
        self.assertEqual(self.record(by_hand["candidate_id"])["made"]["product_added"], {"src/shared_1.h": "unit-shared"})
        # The settle: the other unit of each group needs the group's host, and the host holds the shared file.
        settled = self.settle()
        self.assertEqual(settled["ties"], [{"group": "passages-1", "unit": "unit-scene-b", "needs": "unit-shared"},
                                           {"group": "passages-3", "unit": "unit-scene-b", "needs": "unit-scene-a"}])
        units = {unit["id"]: unit["paths"] for unit in UNITS[1:]}
        self.assertEqual(settled["base"], {name: size for name, size in self.information(
            merged["candidate_id"], units, added).items() if name in ("unit-shared", "unit-scene-a", "unit-scene-b")})
        self.assertGreater(settled["base"]["unit-shared"], self.information(merged["candidate_id"], units)["unit-shared"])
        # From then on the first unit by id may not change the file, and the host may.
        self.refused(self.author(capabilities=["unit-scene-b"]), "product_other_unit", ["src/shared_1.h"])
        saved = self.author(capabilities=["unit-shared"])
        self.assertEqual(saved["outcome"], "done", saved)
        self.assertTrue(self.files(saved["candidate_id"])["src/shared_1.h"].endswith("/* looked again */\n"))

    def test_a_group_s_call_may_not_change_a_file_of_its_own_units_that_is_not_the_group_s(self):
        first = self.frozen({"passages-1": {"implement": ["share ease", "share touch_b", "share"]}}, max_attempts=12)
        self.find()
        # src/common.h is the host's and src/scene_b.c the other unit's: files of the call's units, and none of
        # the two is a file of the group.
        for paths in (["src/common.h"], ["src/scene_b.c"]):
            with self.subTest(paths=paths):
                self.refused(self.author(passages="passages-1"), "product_outside_passages", paths)
                self.assertEqual(ledger.candidate(film.read_state(self.config)), first)
        saved = self.author(passages="passages-1")
        self.assertEqual(saved["outcome"], "done", saved)
        self.assertEqual(self.changed(saved["candidate_id"], first), {*HELP, "src/shared_1.h"})

    def test_a_group_s_call_may_not_change_the_mode_alone_of_a_file_outside_its_group(self):
        first = self.frozen({"passages-1": {"implement": ["share exec:tools/score.py", "share exec:src/extra_b.h"]}})
        self.find()
        self.assertEqual(self.record(first)["archive"]["modes"]["tools/score.py"], 0o644)
        self.refused(self.author(passages="passages-1"), "product_outside_passages", ["tools/score.py"])
        # The mode of a file of the group is the group's to change.
        saved = self.author(passages="passages-1")
        self.assertEqual(saved["outcome"], "done", saved)
        self.assertEqual(self.record(saved["candidate_id"])["archive"]["modes"]["src/extra_b.h"], 0o755)

    def test_what_a_group_moved_into_its_host_is_the_host_s_to_hold_after_the_settle_and_its_allowance_counts_from_there(self):
        # Scene B's header holds two hundred functions more, which no other file holds; the group's author moves
        # them into the new file with the passages: the group holds what it held, and the host that much more.
        self.write("src/extra_b.h", "/* Helpers of scene B. */\n" + HELPERS + TAIL)
        self.commit("More in scene B's header")
        first = self.frozen({"passages-1": {"implement": ["share tail"]},
                             "unit-shared": {"implement": ["note:src/common.h", "grow:src/shared_1.h"]}}, max_attempts=12)
        self.find()
        second = self.author(passages="passages-1")
        self.assertEqual(second["outcome"], "done", second)
        self.assertNotIn("only_b_", self.files(second["candidate_id"])["src/extra_b.h"])
        settled = self.settle()
        shared = ["src/common.h", "src/extra_s.h"]
        before = self.information(first, {"unit-shared": shared})["unit-shared"]
        self.assertEqual(settled["base"]["unit-shared"],
                         self.information(second["candidate_id"], {"unit-shared": [*shared, "src/shared_1.h"]})["unit-shared"])
        self.assertGreater(settled["base"]["unit-shared"], before + product_drafts.ALLOWANCE)
        # The host's next save holds all of that, and a line more: it is taken.
        third = self.author(capabilities=["unit-shared"])
        self.assertEqual(third["outcome"], "done", third)
        self.assertTrue(self.files(third["candidate_id"])["src/common.h"].endswith("/* looked again */\n"))
        # More than the allowance beyond what the settle found is refused, as it is of every unit.
        saved = self.author(capabilities=["unit-shared"])
        self.assertEqual((saved["outcome"], saved["codes"]), ("rejected", ["integration_rejected", "product_unit_grew"]))
        self.assertEqual(set(self.rejection(saved)["categories"]["product_unit_grew"]), {"unit-shared", product_drafts.WHOLE})

    def test_the_settle_keeps_the_groups_that_stayed_and_its_base_and_ties_name_their_units_alone(self):
        self.frozen({"passages-1": {"implement": ["share"]}, "passages-2": {"implement": ["share"]}}, max_attempts=12)
        self.find()
        second = self.author(passages="passages-1")["candidate_id"]
        third = self.author(passages="passages-2")["candidate_id"]
        self.assertEqual(self.changed(third, second), {*SCENES, "src/shared_2.inc"})
        # The second group's change is put back, as the order does it where the film differs; the third group
        # never had a call.
        back = self.call("revert_product_changes", reason="The second group's change, put back", unit="passages-2",
                         files=[*SCENES, "src/shared_2.inc"], candidate_id=second)
        self.assertEqual((back["outcome"], back["files"]), ("done", [*SCENES, "src/shared_2.inc"]))
        settled = self.settle()
        self.assertEqual((settled["outcome"], settled["candidate"]), ("done", back["candidate_id"]))
        self.assertEqual((settled["kept"], settled["unchanged"]), (["passages-1"], ["passages-2", "passages-3"]))
        self.assertEqual(settled["ties"], [{"group": "passages-1", "unit": "unit-scene-b", "needs": "unit-shared"}])
        units = {unit["id"]: unit["paths"] for unit in UNITS[1:]}
        sizes = self.information(back["candidate_id"], units, {"src/shared_1.h": "unit-shared"})
        self.assertEqual(settled["base"], {"unit-scene-b": sizes["unit-scene-b"], "unit-shared": sizes["unit-shared"]})
        # A group that did not stay counts the tokens it counted.
        counts = settled["group_tokens"]
        self.assertLess(counts["passages-1"]["after"], counts["passages-1"]["before"])
        for name in settled["unchanged"]:
            self.assertEqual(counts[name]["after"], counts[name]["before"])

    def test_the_find_wants_a_first_candidate_reads_no_kept_path_and_names_no_new_file_at_a_path_that_is_taken(self):
        # The original holds a file where the first group's new file would lie, which no render reads.
        self.write("src/shared_1.inc", "/* Notes of an earlier cut: no scene reads them. */\n")
        self.commit("A file at a path a group would name")
        self.start({"unit-scene-a": {"implement": ["add:src/shared_2.h"]}}, max_attempts=12)
        for name in film.FREEZE:
            self.assertNotIn(invoke(self.config, name).get("outcome"), ("blocked", "failed"), name)
        early = self.find()
        self.assertEqual(early["outcome"], "blocked", early)
        self.assertIn("start_from_original", early["reason"])
        first = self.call("start_from_original")["candidate_id"]
        self.assertNotIn("src/shared_1.inc", self.files(first))
        # And a unit's call added a file where the second group's would lie: the candidate holds it, the original not.
        second = self.author(capabilities=["unit-scene-a"])
        self.assertEqual(second["outcome"], "done", second)
        self.assertEqual(self.record(second["candidate_id"])["made"]["product_added"], {"src/shared_2.h": "unit-scene-a"})
        # Scene B's helpers are a file the job keeps as the original's: it is not read, so the helpers are no group.
        with patch.object(product_steps, "kept_files", return_value={"src/extra_b.h"}):
            found = self.find()
        self.assertEqual(found["outcome"], "done", found)
        self.assertEqual(found["candidate"], second["candidate_id"])
        self.assertEqual([(group["id"], group["files"], group["file"]) for group in found["groups"]],
                         [("passages-1", SCENES, "src/shared_1_1.inc"), ("passages-2", TONE, "src/shared_2_1.h")])

    def test_a_call_counted_after_it_ends_takes_no_group_and_a_group_is_told_how_many_passages_more_it_has(self):
        self.frozen({})
        with patch.object(product_passages, "MAX_TOLD", 1):
            self.find()
        after = self.call("run_agent", role="implement", charge="after", passages="passages-1")
        self.assertEqual(after["outcome"], "blocked", after)
        self.assertIn("it takes no request", after["reason"])
        self.assertFalse(list(self.calls.iterdir()))
        # Each group has two passages, one a file; the job lists one of them and says that there is one more.
        self.assertEqual(self.call("run_agent", role="implement", passages="passages-1")["outcome"], "completed")
        told = self.seen("passages-1", "implement", 1)["product"]["passages"]
        self.assertEqual(([(item["file"], item["first"], item["last"]) for item in told["passages"]], told.get("passages_more")),
                         ([("src/extra_b.h", 2, 9)], 1))
        record = json.loads((self.directory / "product" / product_shared.RECORD).read_text())
        self.assertEqual([group.get("passages_more") for group in record["groups"]], [1, 1, 1])


if __name__ == "__main__":
    unittest.main()
