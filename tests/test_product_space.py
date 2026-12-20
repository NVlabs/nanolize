# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The hidden values of a product's parameter space (product_space): the draw, the commands, the record.

A job draws a few values of the space its block declares, from a secret of its own, and holds
its candidates to what the original renders at them. Nothing here renders: the module says which
values a job draws, which commands render them, and what may be written down of them. The draw is
the same for the same block and secret and unknown without the secret; no value that a declared
command already renders is drawn; and what a sealed contract, a comparison's row and a count say
of the draw gives no value away.
"""
import copy
import json
import os
import stat
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

from nanolize import product_contract, product_space

SAMPLE = Path(__file__).resolve().parents[1] / "docs" / "examples" / "product_video" / "product.json"
KEY, OTHER = "5a" * 32, "c3" * 32


def block(space=None, **changes):
    """The sample film's two commands with a space over its width: 16, 32, ..., 128. How many
    values a space must leave is not asked of these blocks (SizeTests and the block's own tests
    ask it): the functions are held on spaces small enough to say every value of."""
    made = {"kind": "video", "commands": [
        {"id": "film-small", "tier": "probe", "argv": ["./render.sh", "32"], "outputs": ["out/film-32.mp4"]},
        {"id": "film", "argv": ["./render.sh"], "outputs": ["out/film-64.mp4"]}],
        "space": {"argv": ["./render.sh", "{value}"], "outputs": ["out/film-{value}.mp4"],
                  "range": {"from": 16, "to": 128, "step": 16}, **(space or {})}}
    made.update(changes)
    if space and "values" in space:
        del made["space"]["range"]
    with mock.patch.object(product_space, "needed", return_value=0):
        return product_contract.normalize(made)


def wide(**space):
    """The same film with a space that the block's rules take: the widths 16, 24, ..., 128."""
    return block({"range": {"from": 16, "to": 128, "step": 8}, **space})


class ValuesTests(unittest.TestCase):
    def test_a_range_holds_both_ends_where_the_step_reaches_the_upper_one(self):
        self.assertEqual(list(product_space.values(block()["space"])), [16, 32, 48, 64, 80, 96, 112, 128])
        self.assertEqual(list(product_space.values(block({"range": {"from": 1, "to": 10, "step": 4}})["space"])), [1, 5, 9])
        self.assertEqual(list(product_space.values(block({"range": {"from": -2, "to": 1}})["space"])), [-2, -1, 0, 1])

    def test_a_range_is_not_written_out(self):
        wide = product_space.values(block({"range": {"from": 0, "to": 10 ** 15, "step": 3}})["space"])
        self.assertEqual((len(wide), wide[10 ** 14]), (333333333333334, 3 * 10 ** 14))

    def test_a_list_is_its_values_in_their_order(self):
        self.assertEqual(product_space.values(block({"values": ["wide", 320, "4k"]})["space"]), ["wide", 320, "4k"])


class CommandTests(unittest.TestCase):
    def test_the_value_is_written_into_every_argument_and_path_that_names_it(self):
        made = block({"argv": ["./render.sh", "--width={value}", "{value}", "x{value}y{value}"],
                      "outputs": ["out/{value}/film-{value}.mp4", "out/{value}.wav"], "cpus": 8, "gpus": 1, "timeout": 900})
        self.assertEqual(product_space.command(made, 96, "hidden-1"), {
            "id": "hidden-1", "tier": "hidden", "argv": ["./render.sh", "--width=96", "96", "x96y96"],
            "outputs": ["out/96/film-96.mp4", "out/96.wav"], "cpus": 8, "gpus": 1, "timeout": 900})
        plain = product_space.command(block(), 96, "hidden-7")
        self.assertEqual(plain, {"id": "hidden-7", "tier": "hidden", "argv": ["./render.sh", "96"],
                                 "outputs": ["out/film-96.mp4"], "gpus": 0, "timeout": 600})
        self.assertEqual(product_space.command(block({"values": ["wide", "v1.5"]}), "v1.5", "h")["outputs"],
                         ["out/film-v1.5.mp4"])

    def test_a_value_that_gives_no_path_of_its_own_is_refused(self):
        twice = block({"outputs": ["out/a-{value}.mp4", "out/{value}"]})
        made = copy.deepcopy(twice)
        made["space"]["outputs"] = ["out/film.mp4", "out/film.mp4"]  # as no normalized block has it
        with self.assertRaisesRegex(ValueError, "gives no output path a command may write"):
            product_space.command(made, 96, "hidden-1")
        for pattern, value in (("out/{value}.mp4", "../x"), ("out/{value}.mp4", "a\u202eb"), ("{value}/film.mp4", ".git"),
                               ("out/{value}", "")):  # nor has a normalized block such a value
            made["space"]["outputs"] = [pattern]
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "gives no output path"):
                product_space.command(made, value, "hidden-1")

    def test_a_value_a_declared_command_renders_is_seen(self):
        made = block()
        self.assertTrue(product_space.seen(made, 32))   # the probe's own command line
        self.assertTrue(product_space.seen(made, 64))   # another line, the full command's file
        for value in (16, 48, 80, 96, 112, 128):
            self.assertFalse(product_space.seen(made, value), value)
        # A file on the path of a declared output, or of the ranged form's, is its place too.
        below = block({"outputs": ["out/film-{value}.mp4/part.mp4"]})
        self.assertTrue(product_space.seen(below, 64))
        ranged = block(segment={"argv": ["./render.sh", "{first}", "{count}"], "outputs": ["out/film-96.mp4"]})
        self.assertTrue(product_space.seen(ranged, 96))
        self.assertFalse(product_space.seen(ranged, 112))
        # The same command line under another output's name is the same render.
        named = block()
        named["commands"].append({"id": "preview", "tier": "full", "argv": ["./render.sh", "48"],
                                  "outputs": ["out/preview.mp4"], "gpus": 0, "timeout": 600})
        self.assertTrue(product_space.seen(named, 48))
        self.assertFalse(product_space.seen(named, 80))
        # And a value whose path would be longer than a path may be is none a command could render.
        long = block({"values": ["v" * 64, "w"], "outputs": ["out/" + "d" * 950 + "/film-{value}.mp4"]})
        self.assertTrue(product_space.seen(long, "v" * 64))
        self.assertFalse(product_space.seen(long, "w"))
        self.assertEqual(product_space.draw(long, KEY), ["w"])


class DrawTests(unittest.TestCase):
    def keys(self, count):
        return ["%064x" % (number * 7919 + 1) for number in range(count)]

    def test_the_same_block_and_secret_draw_the_same_values(self):
        made = block()
        drawn = product_space.draw(made, KEY)
        self.assertEqual(len(drawn), 2)
        self.assertEqual(len(set(drawn)), 2)
        for _ in range(3):
            self.assertEqual(product_space.draw(copy.deepcopy(made), KEY), drawn)
        self.assertEqual(product_space.draw(made, KEY.upper().lower()), drawn)

    def test_another_secret_draws_values_of_its_own(self):
        made = block()
        draws = {tuple(product_space.draw(made, key)) for key in self.keys(60)}
        self.assertGreater(len(draws), 15)  # of the 30 ordered pairs of six values

    def test_another_block_draws_values_of_its_own(self):
        longer = block({"timeout": 900})
        self.assertGreater(sum(product_space.draw(block(), key) != product_space.draw(longer, key) for key in self.keys(40)), 10)

    def test_no_seen_value_is_drawn_and_none_twice(self):
        made = block({"samples": 4})
        for key in self.keys(300):
            drawn = product_space.draw(made, key)
            self.assertEqual(len(drawn), 4)
            self.assertEqual(len(set(drawn)), 4)
            self.assertFalse({32, 64} & set(drawn), drawn)
            self.assertLessEqual(set(drawn), {16, 48, 80, 96, 112, 128})

    def test_every_value_that_is_not_seen_is_as_likely_as_another(self):
        made = block({"samples": 1})
        drawn = Counter(product_space.draw(made, key)[0] for key in self.keys(3000))
        self.assertEqual(set(drawn), {16, 48, 80, 96, 112, 128})
        self.assertGreater(min(drawn.values()), 400)  # 500 each, were the draw even
        self.assertLess(max(drawn.values()), 600)

    def test_a_space_of_many_values_is_drawn_from_at_once(self):
        wide = block({"range": {"from": 0, "to": 10 ** 15, "step": 3}, "samples": 4})
        drawn = product_space.draw(wide, KEY)
        self.assertEqual(len(set(drawn)), 4)
        self.assertTrue(all(value % 3 == 0 and 0 <= value <= 10 ** 15 for value in drawn))
        self.assertGreater(max(drawn), 10 ** 12)

    def test_where_few_values_are_left_they_are_found(self):
        # Of three values the commands render two: the third is the draw, with every secret.
        few = block({"values": [32, 64, 96]})
        for key in self.keys(40):
            self.assertEqual(product_space.draw(few, key), [96])
        none = block({"values": [32, 64]})
        self.assertEqual(product_space.draw(none, KEY), [])
        # Also where the one that is left is one of many: sixteen commands render sixteen of seventeen values.
        crowded = block({"values": list(range(1, 18)), "samples": 1})
        crowded["commands"] = [{"id": "c%d" % number, "tier": "full", "argv": ["./render.sh", str(number)],
                                "outputs": ["out/c%d.mp4" % number], "gpus": 0, "timeout": 600} for number in range(1, 17)]
        for key in self.keys(300):
            self.assertEqual(product_space.draw(crowded, key), [17])

    def test_where_the_draws_fail_the_values_are_gone_through_from_a_place_the_secret_chooses(self):
        # Two of 64 values are left, far from each other. With no draw tried, the going through decides: were it
        # from the first value every time, the first of the two would be every job's.
        few = block({"values": list(range(64)), "samples": 1})
        few["commands"] = [{"id": "c%d" % number, "tier": "full", "argv": ["./render.sh", str(number)],
                            "outputs": ["out/c%d.mp4" % number]} for number in range(64) if number not in (5, 40)]
        with mock.patch.object(product_space, "TRIES", 0):
            drawn = Counter(product_space.draw(few, key)[0] for key in self.keys(80))
        self.assertEqual(set(drawn), {5, 40})
        self.assertGreater(min(drawn.values()), 15, drawn)

    def test_a_word_that_would_favour_the_small_numbers_is_drawn_again(self):
        source = product_space._Source(bytes(32), b"subject")
        words = iter([(1 << 128) - 1, 5])  # of three: the first is beyond the last whole multiple of three
        with mock.patch.object(source, "_word", lambda: next(words)):
            self.assertEqual(source.randrange(3), 2)
        for bound in (0, -1, (1 << 120) + 1):
            with self.assertRaises(ValueError):
                source.randrange(bound)

    def test_a_block_without_a_space_draws_nothing(self):
        without = product_contract.normalize(json.loads(SAMPLE.read_text()))
        self.assertNotIn("space", without)
        self.assertEqual(product_space.draw(without, KEY), [])
        self.assertEqual(product_space.commands(without, []), [])
        self.assertEqual(product_space.extended(without, []), without)

    def test_a_secret_is_64_hexadecimal_characters(self):
        for key in (None, "", "5a" * 31, "5A" * 32, "zz" * 32, 5, b"5a" * 32):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "64 hexadecimal characters"):
                product_space.draw(block(), key)


class SecretTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.job = Path(temporary.name).resolve() / "job"
        self.job.mkdir()

    def test_a_job_has_one_secret_for_its_account_alone(self):
        key = product_space.secret(self.job)
        self.assertRegex(key, r"\A[0-9a-f]{64}\Z")
        path = self.job / "product" / "space-secret"
        self.assertEqual(path.read_text(), key + "\n")
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(path.parent.stat().st_mode) & 0o077, 0)
        for _ in range(3):
            self.assertEqual(product_space.secret(self.job), key)  # asked again: the same one, written once
        self.assertEqual(product_space.secret(str(self.job)), key)
        other = self.job.parent / "other"
        other.mkdir()
        self.assertNotEqual(product_space.secret(other), key)
        self.assertNotEqual(product_space.new_secret(), product_space.new_secret())

    def test_whoever_compares_reads_the_secret_and_makes_none(self):
        # Before the freeze made one, and after it is gone: no secret, and nothing is written.
        self.assertIsNone(product_space.secret(self.job, make=False))
        self.assertEqual(list(self.job.iterdir()), [])
        key = product_space.secret(self.job)
        self.assertEqual(product_space.secret(self.job, make=False), key)
        (self.job / "product" / "space-secret").unlink()
        self.assertIsNone(product_space.secret(self.job, make=False))
        self.assertFalse((self.job / "product" / "space-secret").exists())
        # A secret that is forgotten is gone, and the next one made is another.
        again = product_space.secret(self.job)
        product_space.forget(self.job)
        product_space.forget(self.job)  # nothing there: nothing happens
        self.assertIsNone(product_space.secret(self.job, make=False))
        self.assertNotEqual(product_space.secret(self.job), again)
        key = product_space.secret(self.job)
        # No secret opens no commitment.
        made = block()
        record = product_space.sealed(made, product_space.draw(made, key), key)
        self.assertTrue(product_space.opens(record, made, key))
        self.assertFalse(product_space.opens(record, made, None))
        # A file there that is no secret is said, to a reader too.
        (self.job / "product" / "space-secret").write_text("not a secret\n")
        with self.assertRaisesRegex(ValueError, "64 hexadecimal characters"):
            product_space.secret(self.job, make=False)

    def test_a_file_there_that_is_no_secret_is_not_drawn_from(self):
        directory = self.job / "product"
        directory.mkdir()
        (directory / "space-secret").write_text("not a secret\n")
        with self.assertRaisesRegex(ValueError, "64 hexadecimal characters"):
            product_space.secret(self.job)
        (directory / "space-secret").unlink()
        (self.job / "elsewhere").write_text("5a" * 32 + "\n")
        os.symlink(self.job / "elsewhere", directory / "space-secret")
        with self.assertRaisesRegex(ValueError, "no ordinary file"):
            product_space.secret(self.job)


class SizeTests(unittest.TestCase):
    """A draw is unknown only among clearly more values than are drawn: what a space must leave."""

    def test_a_space_must_leave_eight_values_or_four_for_each_one_drawn(self):
        self.assertEqual((product_space.MIN_LEFT, product_space.PER_SAMPLE), (8, 4))
        self.assertEqual([product_space.needed({"samples": samples}) for samples in (1, 2, 3, 4)], [8, 8, 12, 16])

    def test_the_values_no_declared_command_renders_are_counted_as_far_as_asked(self):
        made = block()  # eight widths, of which the commands render two
        self.assertEqual([product_space.left(made, enough) for enough in (1, 4, 6, 7, 8, 100)], [1, 4, 6, 6, 6, 6])
        self.assertEqual(product_space.left(wide(), 100), 13)
        # A long range is not gone through: it has shown what is asked for after a few values.
        long = block({"range": {"from": 0, "to": 10 ** 15}})
        with mock.patch.object(product_space, "seen", wraps=product_space.seen) as asked:
            self.assertEqual(product_space.left(long, 16), 16)
        self.assertLess(asked.call_count, 30)
        # And a space of which nothing is left is gone through no further than LOOKED values.
        asked = []

        def all_seen(block, value):
            asked.append(value)
            if len(asked) > 600:  # the test ends by itself where the bound is not kept
                raise AssertionError("the space is gone through beyond LOOKED values")
            return True

        with mock.patch.object(product_space, "seen", all_seen), mock.patch.object(product_space, "LOOKED", 500):
            self.assertEqual(product_space.left(long, 8), 0)
        self.assertEqual(len(asked), 500)

    def test_a_block_whose_space_leaves_too_few_values_is_refused_when_it_is_read(self):
        raw = json.loads(SAMPLE.read_text())
        space = {"argv": ["./render.sh", "{value}"], "outputs": ["out/film-{value}.mp4"]}

        def read(**more):
            return product_contract.normalize({**raw, "space": {**space, **more}})

        with self.assertRaisesRegex(ValueError, "^Manifest product space: leaves 6 values that no declared command "
                                                "renders, and at least 8 are needed"):
            read(range={"from": 16, "to": 128, "step": 16})
        self.assertEqual(read(range={"from": 16, "to": 160, "step": 16})["space"]["samples"], 2)  # eight are left
        with self.assertRaisesRegex(ValueError, "space: leaves 13 values .* at least 16 are needed"):
            read(range={"from": 16, "to": 128, "step": 8}, samples=4)
        self.assertEqual(read(range={"from": 16, "to": 128, "step": 8}, samples=3)["space"]["samples"], 3)
        # None left, and one left: never a job that is held to no hidden value, or to one everybody knows.
        with self.assertRaisesRegex(ValueError, "space: leaves 0 values that no declared command renders"):
            read(values=[32, 64])
        with self.assertRaisesRegex(ValueError, "space: leaves 1 value that no declared command renders"):
            read(values=[32, 64, 48], samples=1)

    def test_a_value_a_declared_command_renders_under_another_spelling_is_seen(self):
        made = block({"argv": ["./render.sh", "--width", "{value}", "--mode={value}"], "outputs": ["out/w/{value}.mp4"]})
        made["commands"] = [
            {"id": "a", "tier": "probe", "argv": ["./render.sh", "--width=32", "--mode", "32"], "outputs": ["out/small.mp4"]},
            {"id": "b", "tier": "full", "argv": ["./render.sh", "--width", "064", "--mode=+64"], "outputs": ["out/film.mp4"]},
            {"id": "c", "tier": "full", "argv": ["./render.sh", "-w96", "--mode=96"], "outputs": ["out/short.mp4"]}]
        self.assertEqual([value for value in product_space.values(made["space"]) if product_space.seen(made, value)], [32, 64])
        # A word is held as it is written, and an argument that only looks like a setting is one word.
        words = block({"argv": ["./render.sh", "--scene={value}", "a=b"], "outputs": ["out/{value}.mp4"],
                       "values": ["intro", "Intro", "outro"]})
        words["commands"] = [{"id": "a", "tier": "full", "argv": ["./render.sh", "--scene", "intro", "a=b"],
                              "outputs": ["out/a.mp4"]}]
        self.assertEqual([product_space.seen(words, value) for value in ("intro", "Intro", "outro")], [True, False, False])
        # ... `scene=intro` after no dash is one argument of the program's, and not the two words `scene intro`.
        apart = block({"argv": ["./render.sh", "scene", "{value}"], "outputs": ["out/{value}.mp4"], "values": ["intro", "outro"]})
        apart["commands"] = [{"id": "a", "tier": "full", "argv": ["./render.sh", "scene=intro"], "outputs": ["out/a.mp4"]}]
        self.assertFalse(product_space.seen(apart, "intro"))
        # A number too long to be one is a word (nothing is converted that could not be).
        self.assertEqual(product_space._plain(["x", "--n=" + "9" * 5000, "007", "-0", "1e3", "0x10"]),
                         ["x", "--n", "9" * 5000, "7", "0", "1e3", "0x10"])

    def test_two_values_of_one_draw_write_files_of_their_own(self):
        # The value x1 writes out/x1.mp4 by the first path, and the value 1 writes it by the second.
        made = block({"outputs": ["out/{value}.mp4", "out/x{value}.mp4"], "values": ["x1", 1, "x2", 2, "x3", 3], "samples": 4})
        with self.assertRaisesRegex(ValueError, "write the same file"):
            product_space.commands(made, ["x1", 1])
        both = 0
        for key in ["%064x" % (number * 104729 + 3) for number in range(300)]:
            drawn = product_space.draw(made, key)
            product_space.commands(made, drawn)  # never two that meet
            self.assertEqual(len(drawn), 3, drawn)  # one of each pair, and no more are there
            both += {"x1", 1} <= set(drawn)
        self.assertEqual(both, 0)


class CommandsTests(unittest.TestCase):
    def test_one_command_for_each_drawn_value_after_the_blocks_own(self):
        made = block()
        before = copy.deepcopy(made)
        whole = product_space.extended(made, [96, 112])
        self.assertEqual(made, before)  # a copy
        self.assertEqual([item["id"] for item in whole["commands"]], ["film-small", "film", "hidden-1", "hidden-2"])
        self.assertEqual(product_space.ids(whole), ["hidden-1", "hidden-2"])
        self.assertEqual(product_space.ids(made), [])
        self.assertEqual(whole["commands"][2:], product_space.commands(made, [96, 112]))
        self.assertEqual([item["argv"] for item in whole["commands"][2:]], [["./render.sh", "96"], ["./render.sh", "112"]])
        # Whatever reads the block's commands by tier still reads its own.
        self.assertEqual([item["id"] for item in product_contract.commands(whole, "full")], ["film"])
        self.assertEqual(product_contract.probe(whole)["id"], "film-small")
        # It is no manifest's block: a manifest may not write the tier.
        with self.assertRaisesRegex(ValueError, "tier must be probe or full"):
            product_contract.normalize(whole)

    def test_an_id_a_declared_command_has_is_passed_over(self):
        made = block()
        made["commands"][1]["id"] = "hidden-1"
        made["commands"].append({**made["commands"][1], "id": "hidden-3", "outputs": ["out/other.mp4"], "argv": ["./o"]})
        self.assertEqual([item["id"] for item in product_space.commands(made, [96, 112, 128])],
                         ["hidden-2", "hidden-4", "hidden-5"])

    def test_two_values_that_write_one_file_are_refused(self):
        same = block()
        same["space"]["outputs"] = ["out/space.mp4"]  # a block's rules refuse it where two values are drawn
        self.assertEqual(len(product_space.commands(same, [96])), 1)
        with self.assertRaisesRegex(ValueError, "^Two values of the product's space write the same file"):
            product_space.commands(same, [96, 112])


class RecordTests(unittest.TestCase):
    def test_the_sealed_record_holds_a_count_and_a_commitment_the_job_can_open(self):
        made = block()
        drawn = product_space.draw(made, KEY)
        record = product_space.sealed(made, drawn, KEY)
        self.assertEqual(set(record), {"samples", "commitment"})
        self.assertEqual(record["samples"], 2)
        self.assertRegex(record["commitment"], r"\A[0-9a-f]{64}\Z")
        self.assertEqual(product_space.named(json.dumps(record), made, drawn), [])
        self.assertTrue(product_space.opens(record, made, KEY))
        self.assertTrue(product_space.opens(json.loads(json.dumps(record)), copy.deepcopy(made), KEY))

    def test_another_secret_another_block_or_another_record_does_not_open_it(self):
        made = block()
        record = product_space.sealed(made, product_space.draw(made, KEY), KEY)
        self.assertFalse(product_space.opens(record, made, OTHER))
        self.assertFalse(product_space.opens(record, block({"timeout": 900}), KEY))
        for other in ({**record, "samples": 1}, {**record, "commitment": "0" * 64}, {"samples": 2}, {}, None, [],
                      {**record, "samples": "2"}):
            with self.subTest(other=other):
                self.assertFalse(product_space.opens(other, made, KEY))
        # The values in another order, other values, or the same values of another block are another commitment.
        self.assertNotEqual(product_space.commitment(made, [96, 112], KEY),
                            product_space.commitment(block({"timeout": 900}), [96, 112], KEY))
        self.assertNotEqual(product_space.commitment(made, [96, 112], KEY), product_space.commitment(made, [112, 96], KEY))
        self.assertNotEqual(product_space.commitment(made, [96], KEY), product_space.commitment(made, ["96"], KEY))

    def test_the_commitment_says_nothing_of_the_values_without_the_secret(self):
        # Three values: whoever could try them all would know the draw, were the secret no part of the digest.
        few = block({"values": [16, 48, 96], "samples": 1})
        by_value = {value: {product_space.commitment(few, [value], key) for key in (KEY, OTHER, "01" * 32)}
                    for value in (16, 48, 96)}
        self.assertTrue(all(len(found) == 3 for found in by_value.values()))
        self.assertEqual(len(set().union(*by_value.values())), 9)

    def test_a_row_of_a_hidden_command_says_how_it_ended_and_not_what_ran(self):
        found = {"id": "hidden-1", "tier": "hidden", "status": "different", "bytes_equal": False, "seconds": 1.5,
                 "reason": None, "argv": ["./render.sh", "96"], "outputs": {"out/film-96.mp4": {"digest": "0" * 64}},
                 "files": {"out/film-96.mp4": {"bytes": 3}}, "value": 96,
                 "difference": {"equal": False, "streams": [{"stream": 0, "units": [48, 48], "differs": [[0, 47]]}]}}
        told = product_space.row(found)
        self.assertEqual(set(told), {"id", "tier", "status", "bytes_equal", "seconds", "reason", "difference"})
        self.assertEqual(product_space.named(json.dumps(told), block(), [96]), [])
        told["difference"]["streams"].clear()
        self.assertEqual(len(found["difference"]["streams"]), 1)  # a copy
        declared = {"id": "film", "tier": "full", "status": "identical", "outputs": {"out/film-64.mp4": {}}}
        self.assertIs(product_space.row(declared), declared)
        # Of a build that did not pass, how it ended: the compiler's places and its words are the declared rows'.
        unbuilt = product_space.row({"id": "hidden-1", "tier": "hidden", "status": "not_built", "difference": {"build": {
            "status": "failed", "where": [{"file": "src/scene_a.c", "line": 96, "message": "width 96"}]}}})
        self.assertEqual(unbuilt["difference"]["build"], {"status": "failed"})
        self.assertNotIn("96", json.dumps(unbuilt))

    def test_what_is_counted_of_the_hidden_values(self):
        rows = [{"id": "film", "tier": "full", "status": "identical"},
                {"id": "hidden-1", "tier": "hidden", "status": "identical"},
                {"id": "hidden-2", "tier": "hidden", "status": "different"},
                {"id": "hidden-3", "tier": "hidden", "status": "identical"}]
        self.assertEqual(product_space.counted(rows), {"hidden": 3, "different": 1, "identical": 2})
        self.assertEqual(product_space.counted(rows[:1]), {"hidden": 0})
        self.assertEqual(product_space.counted([]), {"hidden": 0})

    def test_an_author_is_told_one_number_of_the_hidden_values(self):
        def row(name, tier, status):
            return {"id": name, "tier": tier, "status": status, "difference": {"streams": [{"first": 24, "units": [48, 24]}]}}

        rows = [row("film", "full", "different"), row("hidden-1", "hidden", "different"), row("hidden-2", "hidden", "failed"),
                row("hidden-3", "hidden", "not_built"), row("hidden-4", "hidden", "identical"),
                row("hidden-5", "hidden", "within_tolerance"), row("hidden-6", "hidden", "not_compared"),
                row("hidden-7", "hidden", "within_bounds")]
        # How many the candidate did not hold, whatever way: a number, and nothing of a row beside it.
        # (A value whose pictures lie within the bounds of a visual job is held, as one within a tolerance is.)
        self.assertEqual(product_space.differing(rows), 3)
        self.assertIs(type(product_space.differing(rows)), int)
        # A declared row that differs is not counted, and rows that are none are passed over.
        self.assertEqual(product_space.differing(rows[:1]), 0)
        self.assertEqual(product_space.differing([None, "hidden", {"tier": "hidden"}]), 0)
        # A row that says nothing of the candidate is not held against it.
        self.assertEqual(product_space.differing(rows[-2:-1]), 0)
        # Every way a row can end is decided here.
        from nanolize import product_result
        self.assertEqual(set(product_space.NOT_HELD) | {"identical", "within_tolerance", "within_bounds", "not_compared"},
                         set(product_result.STATUSES))

    def test_what_gives_a_drawn_value_away(self):
        made = block()
        drawn = [96, 112]
        told = json.dumps(product_space.commands(made, drawn))
        self.assertEqual(product_space.named(told, made, drawn), ["112", "96", "out/film-112.mp4", "out/film-96.mp4"])
        # The block itself (its space is the project's public word) and the declared commands give none away.
        self.assertEqual(product_space.named(json.dumps(made), made, drawn), [])
        self.assertEqual(product_space.named("the film was rendered at out/film-64.mp4", made, drawn), [])
        self.assertEqual(product_space.named("see out/film-96.mp4", made, drawn), ["out/film-96.mp4"])
        self.assertEqual(product_space.named("it ran ./render.sh 112.", made, drawn), ["112"])
        self.assertEqual(product_space.named("1120 frames, 196 tokens, 9.6 s, film-96x54", made, drawn), [])


if __name__ == "__main__":
    unittest.main()
