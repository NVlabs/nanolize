# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What an author is told never ran of a file that copies were merged into.

The job counts what ran in a render of the ORIGINAL, where a copy is a file of its own with counts
of its own. merge_identical_files then makes the copy one line that includes the file it is a copy
of, and from there on what ran through the copy runs in that file. So the counts of the copies that
were merged into a file are counts of that file too (product_steps.merged_copies, read by ``unrun``
and ``lines_told``): a function or a range is told only where it ran in the file and through none of
its copies, and a copy without counts leaves nothing to tell. Copies that were not merged change
nothing. Here without a render, and once on a real job of the sample film (the tool's answer, the
candidate's record and what a call is then told).
"""
import hashlib
import json
import shutil
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import product_film as film
import product_sample
from nanolize import job_tools
from nanolize.job_tools import ledger, product_steps

# One header, as the original holds it under several names. Line 5 and the closing braces have no counts.
TEXT = ["static int base(int x) {",
        "    return x + 1;",
        "}",
        "static int helper(int x) {",
        "    /* twice the value, and seven */",
        "    int doubled = x * 2;",
        "    int shifted = doubled + 7;",
        "    return shifted;",
        "}",
        "static int spare(int x) {",
        "    int tripled = x * 3;",
        "    return tripled - 1;",
        "}"]
HELPER, SPARE = {"name": "helper", "line": 4}, {"name": "spare", "line": 10}
# What a program that calls neither helper nor spare leaves of the header, one that calls helper, one that calls spare.
NEITHER = {"never": [[4, 4], [6, 8], [10, 12]], "ran": [[1, 2]], "whole": [[4, 9], [10, 13]]}
CALLS_HELPER = {"never": [[10, 12]], "ran": [[1, 2], [4, 4], [6, 8]], "whole": [[10, 13]]}
CALLS_SPARE = {"never": [[4, 4], [6, 8]], "ran": [[1, 2], [10, 12]], "whole": [[4, 9]]}
SPARE_LINES = {"lines": [10, 13], "text": ["static int spare(int x) {", "int tripled = x * 3;", "return tripled - 1;", "}"]}
HELPER_LINES = {"lines": [4, 9], "first": "static int helper(int x) {", "last": "}"}


class Original:
    """The files of the original's commit (product_drafts.Original's two readers): every name holds TEXT,
    and a name of ``other`` holds it behind one more line."""

    def __init__(self, *names, other=()):
        self.held, self.other = set(names), set(other)

    def names(self):
        return set(self.held)

    def read(self, name):
        return ("\n".join([*(["/* another file */"] if name in self.other else []), *TEXT]) + "\n").encode() \
            if name in self.held else None


def journal(*lines):
    """A job's state that holds these journal lines and no candidate of its own."""
    return types.SimpleNamespace(history=list(lines), progress={}, job_dir=Path("."))


def merge(includes, status="ok"):
    return {"tool": "merge_identical_files", "status": status, "result": {"outcome": "done", "includes": includes}}


class Told(unittest.TestCase):
    def setUp(self):
        self.drafts = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def draft(self, **files):
        """The drafts a call starts from: a file as the original holds it (None), or the one line a merge left."""
        for name, includes in files.items():
            (self.drafts / name).write_text("\n".join(TEXT) + "\n" if includes is None else '#include "%s"\n' % includes)

    def told(self, hints, name, copies, original):
        return (product_steps.unrun(hints, {name}, copies),
                product_steps.lines_told(hints, {name}, self.drafts, original, {}, copies))

    def test_what_ran_through_a_merged_copy_is_not_told_of_the_kept_file_and_what_ran_in_neither_is(self):
        # a.h's own program calls neither function; the program that read the copy b.h calls helper.
        hints = {"unrun": {"a.h": [HELPER, SPARE], "b.h": [SPARE]}, "lines": {"a.h": NEITHER, "b.h": CALLS_HELPER},
                 "nothing_for": []}
        self.draft(**{"a.h": None, "b.h": "a.h"})
        copies = product_steps.merged_copies(journal(merge({"b.h": "a.h"})))
        functions, lines = self.told(hints, "a.h", copies, Original("a.h", "b.h"))
        # helper runs in a.h since the merge, as it ran through b.h when the job counted: spare alone ran nowhere.
        self.assertEqual(functions, {"unrun": {"a.h": ["spare"]}})
        # No line of helper: neither one of its statements nor the comment and the brace inside it, which have no
        # counts (the function is told whole only where no copy saw a line of it run). spare is told whole.
        self.assertEqual(lines, {"unrun_lines": {"a.h": [SPARE_LINES]}})
        # The same function at another line is another function: nothing says that it ran.
        moved = {**hints, "unrun": {"a.h": [HELPER, SPARE], "b.h": [{"name": "spare", "line": 11}]}}
        self.assertEqual(product_steps.unrun(moved, {"a.h"}, {"a.h": ["b.h"]}), {})

    def test_a_copy_without_counts_leaves_nothing_to_tell_of_the_kept_file(self):
        self.draft(**{"a.h": None, "b.h": "a.h"})
        copies, original = {"a.h": ["b.h"]}, Original("a.h", "b.h")
        # The copy's counts are missing, or its program was not built by the render that was counted: it may have run.
        missing = {"unrun": {"a.h": [HELPER, SPARE]}, "lines": {"a.h": NEITHER}, "nothing_for": ["b.h"]}
        self.assertEqual(self.told(missing, "a.h", copies, original), ({}, {}))
        self.assertEqual(self.told({**missing, "nothing_for": []}, "a.h", copies, original), ({}, {}))
        # Known by its functions alone (no lines are kept of it): the functions are told, and no line.
        named = {"unrun": {"a.h": [HELPER, SPARE], "b.h": [SPARE]}, "lines": {"a.h": NEITHER}, "nothing_for": []}
        self.assertEqual(self.told(named, "a.h", copies, original), ({"unrun": {"a.h": ["spare"]}}, {}))
        # A copy that was another text in the original (the two became the same since): its numbers are of other
        # lines, so nothing is told of the file's lines; and one that cannot be looked through.
        both = {"unrun": {}, "lines": {"a.h": NEITHER, "b.h": CALLS_HELPER}, "nothing_for": []}
        self.assertEqual(self.told(both, "a.h", copies, Original("a.h", "b.h", other=["b.h"]))[1], {})
        with patch.object(product_steps, "MAX_TEXT", len("\n".join(TEXT)) + 1):
            self.assertEqual(self.told(both, "a.h", copies, Original("a.h", "b.h", other=["b.h"]))[1], {})
        # Without the merge the file is told what its own counts say.
        self.assertEqual(self.told(missing, "a.h", {}, original)[0], {"unrun": {"a.h": ["helper", "spare"]}})
        self.assertEqual(self.told(both, "a.h", {}, Original("a.h", "b.h", other=["b.h"]))[1],
                         {"unrun_lines": {"a.h": [{"lines": [4, 13], "first": "static int helper(int x) {", "last": "}"}]}})

    def test_copies_that_were_not_merged_keep_what_their_own_counts_say(self):
        # The same bytes twice in the original, and both files still stand: each is its own program's file.
        hints = {"unrun": {"a.h": [HELPER, SPARE], "b.h": [SPARE]}, "lines": {"a.h": NEITHER, "b.h": CALLS_HELPER},
                 "nothing_for": []}
        self.draft(**{"a.h": None, "b.h": None})
        original = Original("a.h", "b.h")
        none = product_steps.merged_copies(journal({"tool": "run_agent", "status": "ok", "result": {"outcome": "done"}}))
        self.assertEqual(none, {})
        whole = {"lines": [4, 13], "first": "static int helper(int x) {", "last": "}"}
        for copies in (none, None):
            self.assertEqual(self.told(hints, "a.h", copies, original),
                             ({"unrun": {"a.h": ["helper", "spare"]}}, {"unrun_lines": {"a.h": [whole]}}))
            self.assertEqual(self.told(hints, "b.h", copies, original), (
                {"unrun": {"b.h": ["spare"]}},
                {"unrun_lines": {"b.h": [{"lines": [10, 13], "text": [line.strip() for line in TEXT[9:]]}]}}))
        # Field for field what a call was told before the copies were looked at.
        self.assertEqual(product_steps.unrun(hints, {"a.h", "b.h"}, none), product_steps.unrun(hints, {"a.h", "b.h"}))
        self.assertEqual(product_steps.lines_told(hints, {"a.h", "b.h"}, self.drafts, original, {}, none),
                         product_steps.lines_told(hints, {"a.h", "b.h"}, self.drafts, original))

    def test_each_of_two_kept_files_of_one_merge_is_told_by_its_own_copies(self):
        # Four files of the same bytes: b1.h became a line that includes a1.h, b2.h one that includes a2.h.
        hints = {"unrun": {"a1.h": [HELPER, SPARE], "b1.h": [SPARE], "a2.h": [HELPER, SPARE], "b2.h": [HELPER]},
                 "lines": {"a1.h": NEITHER, "b1.h": CALLS_HELPER, "a2.h": NEITHER, "b2.h": CALLS_SPARE}, "nothing_for": []}
        self.draft(**{"a1.h": None, "b1.h": "a1.h", "a2.h": None, "b2.h": "a2.h"})
        original = Original("a1.h", "b1.h", "a2.h", "b2.h")
        copies = product_steps.merged_copies(journal(merge({"b1.h": "a1.h", "b2.h": "a2.h"})))
        self.assertEqual(copies, {"a1.h": ["b1.h"], "a2.h": ["b2.h"]})
        self.assertEqual(self.told(hints, "a1.h", copies, original),
                         ({"unrun": {"a1.h": ["spare"]}}, {"unrun_lines": {"a1.h": [SPARE_LINES]}}))
        self.assertEqual(self.told(hints, "a2.h", copies, original),
                         ({"unrun": {"a2.h": ["helper"]}}, {"unrun_lines": {"a2.h": [HELPER_LINES]}}))
        # One call for both files is told the same of each.
        self.assertEqual(product_steps.unrun(hints, {"a1.h", "a2.h"}, copies), {"unrun": {"a1.h": ["spare"], "a2.h": ["helper"]}})


class Read(unittest.TestCase):
    """merged_copies: which copies were merged into which file, by the job's journal and its candidates' records."""

    def test_every_merge_of_the_job_counts_and_a_copy_of_a_copy_is_a_copy_of_the_file_it_reaches(self):
        state = journal(merge({"b.h": "a.h", "y.h": "x.h"}), {"tool": "compare_product", "status": "ok", "result": {}},
                        merge({"c.h": "a.h"}), merge({"a.h": "z.h"}))
        self.assertEqual(product_steps.merged_copies(state),
                         {"a.h": ["b.h", "c.h"], "x.h": ["y.h"], "z.h": ["a.h", "b.h", "c.h"]})
        # Two files that each became a copy of the other at some time (one was put back between) are each other's.
        self.assertEqual(product_steps.merged_copies(journal(merge({"b.h": "a.h"}), merge({"a.h": "b.h"}))),
                         {"a.h": ["b.h"], "b.h": ["a.h"]})

    def test_a_merge_that_did_not_return_and_an_answer_of_another_shape_name_no_copy(self):
        state = journal(merge({"b.h": "a.h"}, status="failed"), merge(["b.h"]), merge({"b.h": 3, "a.h": "a.h"}),
                        {"tool": "merge_identical_files", "status": "ok",
                         "result": {"outcome": "unchanged", "files": [], "kept": []}},
                        {"tool": "revert_product_changes", "status": "ok", "result": {"includes": {"b.h": "a.h"}}})
        self.assertEqual(product_steps.merged_copies(state), {})

    def test_a_merge_whose_journal_line_was_lost_is_found_by_its_candidate_s_record(self):
        with tempfile.TemporaryDirectory() as directory:
            job = Path(directory)
            (job / ledger.ROOT).mkdir()

            def record(name, made):
                data = json.dumps({"id": name, "made": made}).encode()
                (job / ledger.ROOT / (name + ".json")).write_bytes(data)
                return hashlib.sha256(data).hexdigest()
            # The state head names two candidates that no journal line names: the merge's, and one an author made.
            records = {"candidate-2": record("candidate-2", {"by": "copies", "includes": {"b.h": "a.h"}}),
                       "candidate-3": record("candidate-3", {"by": "author", "includes": {"c.h": "a.h"}})}
            state = types.SimpleNamespace(history=[], progress={ledger.HEAD: {"records": records}}, job_dir=job)
            self.assertEqual(product_steps.merged_copies(state), {"a.h": ["b.h"]})


class Film(film.FilmJob):
    """The merge on a real job of the sample film: the copy of the shared header belongs to the second scene's unit."""

    def test_the_merge_says_which_file_each_copy_includes_and_the_kept_file_s_unit_is_told_by_the_copy_s_counts_too(self):
        (self.root / "src" / "extra").mkdir()
        shutil.copy2(self.root / "src" / "common.h", self.root / "src" / "extra" / "common.h")
        product_sample.edit(self.root, "src/scene_b.c", '#include "common.h"', '#include "extra/common.h"')
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "A copy of the shared header")
        units = [{**unit, "paths": [*unit["paths"], "src/extra/common.h"]} if unit["id"] == "unit-scene-b" else unit
                 for unit in film.FILM_UNITS]
        with patch.object(film, "FILM_UNITS", units):
            self.frozen({})
        # As the counting render would have left it: the first scene's program ran wave, the second scene's (which
        # read the copy) ran to8, and ease ran in neither.
        to8, wave, ease = ({"name": name, "line": line} for name, line in (("to8", 10), ("wave", 15), ("ease", 20)))
        (self.directory / "product" / "coverage.json").write_text(json.dumps({
            "unrun": {"src/common.h": [to8, ease], "src/extra/common.h": [wave, ease]},
            "lines": {"src/common.h": {"never": [[10, 12], [20, 21]], "ran": [[15, 16]], "whole": [[10, 13], [20, 22]]},
                      "src/extra/common.h": {"never": [[15, 16], [20, 21]], "ran": [[10, 12]], "whole": [[15, 17], [20, 22]]}},
            "languages": {"c": True}, "nothing_for": []}))
        text = [line.strip() for line in self.original("src/common.h").splitlines()]
        merged = self.call("merge_identical_files", reason="The copies among the files")
        self.assertEqual((merged.get("outcome"), merged.get("files"), merged.get("kept")),
                         ("done", ["src/extra/common.h"], ["src/common.h"]), merged)
        # The answer and the candidate's record say which file the copy includes since.
        self.assertEqual(merged["includes"], {"src/extra/common.h": "src/common.h"})
        state = film.read_state(self.config)
        record = next(item for item in ledger.candidates(state) if item["id"] == merged["candidate_id"])
        self.assertEqual(record["made"]["includes"], {"src/extra/common.h": "src/common.h"})
        self.assertEqual(product_steps.merged_copies(state), {"src/common.h": ["src/extra/common.h"]})
        # From here on to8 of the shared header is what the second scene runs: its unit is told ease alone.
        self.call("run_agent", role="implement", capabilities=["unit-shared"])
        self.assertEqual(self.seen("unit-shared", "implement", 1)["product"]["unit"], {
            "ids": ["unit-shared"], "files": ["src/common.h"], "unrun": {"src/common.h": ["ease"]},
            "unrun_lines": {"src/common.h": [{"lines": [20, 22], "text": text[19:22]}]}})
        # The tool says what the field is.
        self.assertIn("includes which file each replaced copy includes since", job_tools.lookup("merge_identical_files").summary)


if __name__ == "__main__":
    unittest.main()
