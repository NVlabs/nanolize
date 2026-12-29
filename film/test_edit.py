"""Offline checks for picture timing, caption cues and film coverage."""
import json
from collections import Counter, defaultdict
from pathlib import Path
import unittest
import tempfile

import numpy as np

from . import color, press
from .native.__main__ import render_order, timeline
from .sea import layers

ROOT = Path(__file__).resolve().parents[1]


class EditTests(unittest.TestCase):
    def test_join_and_labels(self):
        press.check_edit()
        rows = timeline()
        edit = json.loads((ROOT / "film/edit.json").read_text())
        self.assertEqual(len(edit["clips"]), 46)
        for cut in edit["clips"]:
            for f in range(cut["first"], cut["last"] + 1):
                if f > 4486:
                    self.assertTrue(press.optical.in_print(f))
                elif cut["clip"] == "Roof":
                    self.assertEqual(press.source(f)[0], "roof")
                else:
                    self.assertEqual(rows[f][:2], (cut["clip"], cut["from"] + f - cut["first"]))
        self.assertEqual(rows[3060][:2], ("G.S4", 41))
        self.assertEqual([rows[f][1] for f in range(3375, 3416)], list(range(66, 107)))

    def test_credit_cue(self):
        cue = json.loads((ROOT / "film/edit.json").read_text())["clips"][-1]
        self.assertEqual(cue["first"], 4486 + 93)

    def test_missing_leader(self):
        with tempfile.TemporaryDirectory() as name:
            work = Path(name)
            seq = work / "base/seq"
            seq.mkdir(parents=True)
            (seq / "001940.png").touch()
            with self.assertRaisesRegex(FileNotFoundError, "001939"):
                press.optical.print_reels(work, [1])

    def test_render_coverage(self):
        jobs = defaultdict(list)
        batches = json.loads((ROOT / "reference/batches.json").read_text())
        self.assertEqual(len(batches), 737)
        self.assertEqual([row for k in render_order() for row in batches if row["shot"] == k], batches)
        for batch in batches:
            jobs[batch["shot"]].extend(batch["frames"])
        shots = json.loads((ROOT / "reference/shots.json").read_text())
        self.assertEqual(set(jobs), set(shots))
        for shot, row in shots.items():
            self.assertEqual(sorted(jobs[shot]), list(range(1, row["frames"] + 1)), shot)
        self.assertEqual(sum(map(len, jobs.values())), 4866)

    def test_shot_profiles(self):
        shots = json.loads((ROOT / "reference/shots.json").read_text())
        for key, row in shots.items():
            with self.subTest(shot=key):
                kit = ROOT / "kit"
                if row["kit"] != "shared":
                    kit /= row["kit"]
                self.assertTrue((kit / "craft.py").is_file())
                self.assertEqual(row["lock"]["samples"], 2048)
                self.assertGreater(row["lock"]["time_limit"], 0)
        self.assertTrue(shots["G.S2"]["lights"])

    def test_reels(self):
        ids = [f for first, end in press.REELS.items() for f in range(first, end + 1)]
        self.assertEqual(ids, list(range(1, 4779)))
        self.assertEqual(Counter(press.source(f)[0] for f in ids), {
            "sea": 56, "wing": 139, "map": 111, "roof": 123, "light": 232,
            "optical": 631, "base/seq": 3486})
        self.assertEqual(len(ids) * press.TICKS, 9556000)

    def test_exterior(self):
        ramp = np.repeat(np.arange(256, dtype=np.uint8)[None, :, None], 3, axis=2)
        for f in range(776, 832):
            self.assertEqual(color._look(f), "ocean")
            self.assertEqual(press.source(f), ("sea", np.uint16))
            self.assertEqual(bool(layers(f)), 811 <= f <= 825)
            self.assertEqual(len(layers(f)) == 2, 817 <= f <= 822)
            np.testing.assert_array_equal(color.grade(ramp, f), color.grade(ramp, 775))
        np.testing.assert_array_equal(color.grade(ramp, 4487), ramp.astype(np.uint16) * 257)


if __name__ == "__main__":
    unittest.main()
