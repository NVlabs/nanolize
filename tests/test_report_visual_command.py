# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What a report's data says of where a reading of visual mode was read and of a wider bound."""
import json
from pathlib import Path
import unittest

from nanolize import product_result
from nanolize.report_site import PRODUCT_HIDDEN, _visual

ASSETS = Path(__file__).resolve().parents[1] / "src" / "nanolize" / "assets"
FIRST, SECOND = product_result.VISUAL[0][0], product_result.VISUAL[1][0]
ROWS = [{"id": "film", "tier": "full", "status": "identical"}, {"id": "film-small", "tier": "probe", "status": "within_bounds"},
        {"id": "hidden-1", "tier": PRODUCT_HIDDEN, "status": "within_bounds"}]


def record(first=None, second=None, **top):
    """A delivery's record of visual mode; ``first`` and ``second`` are added to its two figures."""
    return {"bounds": 1, "commands": 2, "share": 0.75, "worst": SECOND, **top,
            "figures": {FIRST: {"reading": 3, "bound": 12, "share": 0.25, **(first or {})},
                        SECOND: {"reading": 2.7, "bound": 3.6, "share": 0.75, **(second or {})}}}


class ReportVisualCommandTests(unittest.TestCase):
    def test_a_record_without_the_keys_gives_the_data_it_gave_before_them(self):
        words = dict(product_result.VISUAL)
        before = {"bounds": 1, "commands": 2, "share": 0.75, "worst": SECOND,
                  "figures": {FIRST: {"what": words[FIRST], "reading": 3, "bound": 12, "share": 0.25},
                              SECOND: {"what": words[SECOND], "reading": 2.7, "bound": 3.6, "share": 0.75}}}
        made = _visual(record(), "visual", ROWS)
        # Byte for byte: the same keys in the same order, and no key of the two new ones with a null in it.
        self.assertEqual(json.dumps(made), json.dumps(before))

    def test_the_command_of_a_figure_passes_only_as_the_id_of_a_command_that_is_not_hidden(self):
        made = _visual(record({"command": "film"}, {"command": "film-small"}, command="film-small"), "visual", ROWS)
        self.assertEqual([made["figures"][FIRST]["command"], made["figures"][SECOND]["command"], made["command"]],
                         ["film", "film-small", "film-small"])
        self.assertEqual(list(made), ["bounds", "commands", "share", "worst", "command", "figures"])
        # A hidden command's id, an id of no row and a value that is no text name no command: null, not the value.
        for unsaid in ("hidden-1", "made-up", "", None, 7, ["film"], {"id": "film"}, True):
            with self.subTest(command=unsaid):
                made = _visual(record({"command": "film"}, {"command": unsaid}, command=unsaid), "visual", ROWS)
                self.assertIsNone(made["figures"][SECOND]["command"])
                self.assertIsNone(made["command"])
                self.assertEqual(made["figures"][FIRST]["command"], "film")
                self.assertNotIn("hidden-1", json.dumps(made))
                self.assertNotIn("made-up", json.dumps(made))

    def test_the_command_at_the_top_is_the_one_of_a_figure_the_record_keeps(self):
        # ``worst`` names no figure this record keeps: the command of nothing is not said.
        made = _visual(record(command="film", worst="no_figure"), "visual", ROWS)
        self.assertEqual([made["worst"], made["command"]], [None, None])

    def test_a_wider_bound_passes_only_as_true_or_false(self):
        made = _visual(record({"widened": False}, {"widened": True}), "visual", ROWS)
        self.assertIs(made["figures"][FIRST]["widened"], False)
        self.assertIs(made["figures"][SECOND]["widened"], True)
        # Any other value is absent: False would say the bound is the version's own, which the record does not.
        for unsaid in (None, 1, 0, "true", [True], {"widened": True}):
            with self.subTest(widened=unsaid):
                made = _visual(record(None, {"widened": unsaid}), "visual", ROWS)
                self.assertNotIn("widened", made["figures"][SECOND])
        # Nothing else below a figure passes beside the two.
        made = _visual(record(None, {"widened": True, "command": "film", "own": 2.4, "output": "out/film.mp4"}), "visual", ROWS)
        self.assertEqual(list(made["figures"][SECOND]), ["what", "reading", "bound", "share", "command", "widened"])

    def test_the_page_says_the_command_and_the_wider_bound_in_the_words_of_the_first_line(self):
        page = (ASSETS / "report.js").read_text(encoding="utf-8")
        figure = {"reading": 2.7, "bound": 3.6, "share": 0.75, "command": "film-small", "widened": True}
        product = {"match": "visual", "acceptance": {"bounds": 1},
                   "commands": [{"id": "film", "tier": "full"}, {"id": "film-small", "tier": "probe"}],
                   "visual": {"commands": 1, "worst": SECOND, "figures": {SECOND: figure}}}
        line = product_result._visual_words(product, "2 commands")
        allowed, _, clauses = line.partition("allowed)")
        self.assertTrue(allowed and clauses, line)
        read, _, wider = clauses.partition("; ")
        self.assertEqual(read, ", read in the quick command film-small")
        # The clause on the wider bound is one text of the page, whole.
        self.assertTrue(wider.startswith("that bound is wider than the version's own, 1.5 times "), wider)
        self.assertIn('"; %s"' % wider, page)
        # The clause on the command is put together from the first line's three pieces, in its order.
        self.assertIn('", read in the "+(worst.row.tier==="probe"?"quick ":"")+"command "+worst.row.id', page)
        figure["command"], figure["widened"] = "film", False
        self.assertTrue(product_result._visual_words(product, "2 commands").endswith("allowed), read in the command film"))
        # What the table and the text over it say of a wider bound is the first line's, shortened.
        self.assertIn("wider than the version's own", wider)
        self.assertIn('" (wider than the version\'s own)"', page)
        self.assertIn("A bound marked wider than the version's own is %s." % wider.partition(", ")[2], page)


if __name__ == "__main__":
    unittest.main()
