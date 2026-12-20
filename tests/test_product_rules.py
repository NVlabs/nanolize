# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The measures a product job reads an author's drafts with, each on both sides of its number.

product_drafts tells text from binary, counts the literal data a text file holds and knows the files
of the original's commit; product_steps.heal_kept puts a kept file of the original back among the
drafts. tests/test_product_authoring.py holds these rules on the sample project and in a job. Here
each number of a rule has a case just below it and one just above it, the measure is timed on text
that was written against it, and the healing is shown the paths it must not follow.

- Text: is_text is said of the whole file, block by block.
- Data: what a number is, the size and the share of the data, the length of an encoded run, and the
  time the measure takes.
- Original: what of a commit is a file of the original's, and that a kept path is no unit's.
- Heal: heal_kept below a link, below a file, at a link, at a directory, and a mode alone.
"""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from types import SimpleNamespace
import unittest

from nanolize import product_drafts
from nanolize import rewrite_stages as stages
from nanolize.job_tools import product_steps

KIB, MIB = 1024, 1024 * 1024
ELF = b"\x7fELF\x02\x01\x01\0" + b"\0" * 56
NOISE = bytes(range(1, 32)) * 200  # binary data that holds no NUL byte: 6,200 bytes, 4,600 of them control bytes
# A table of numbers, well over the size at which a file's data is judged.
TABLE = ("static const unsigned char frame[] = {\n"
         + ",\n".join(", ".join("0x%02x" % ((row * column) % 256) for column in range(16)) for row in range(400))
         + "};\n")
# The processor time, in seconds, that one measure of a text of some hundred thousand characters may take. One
# pass over such a text takes some hundredths of a second; the pattern that took the square of a run's length
# took most of a minute for the shortest of them.
SECONDS = 5.0


def comment(size):
    """``size`` bytes of comment lines."""
    line = b"// a line of comment, as long as the others\n"
    return (line * (size // len(line) + 1))[:size]


def controlled(size, at, count):
    """``size`` bytes of comment of which the ``count`` bytes from ``at`` on are control bytes."""
    data = bytearray(comment(size))
    data[at:at + count] = b"\x01" * count
    return bytes(data)


def numbers(characters):
    """A table of numbers that holds exactly ``characters`` characters, all of them literal data."""
    first = "1" * (2 - characters % 2)
    return first + ",1" * ((characters - len(first)) // 2)


def words(characters):
    """``characters`` letters in words of four: text that is no data."""
    return " ".join(["word"] * (characters // 4) + ["word"[:characters % 4]])


def spent(call, *arguments):
    """The processor time of this process that ``call(*arguments)`` took, and what it returned."""
    start = time.process_time()
    result = call(*arguments)
    return time.process_time() - start, result


class TextTests(unittest.TestCase):
    def test_source_an_empty_file_and_a_legacy_encoding_are_text_at_any_length(self):
        for content in (b"int main(void) { return 0; }\n", b"", comment(64 * KIB), comment(MIB + 17),
                        "// caf\xe9 in a legacy encoding\nint x;\n".encode("latin-1") * 3000,
                        b"\xef\xbb\xbf// a byte order mark, and UTF-8 beyond ASCII: \xc3\xa4 \xe4\xb8\xad\n" * 3000):
            self.assertTrue(product_drafts.is_text(content), content[:40])

    def test_binary_data_behind_a_head_of_text_is_binary(self):
        # Once the first 64 KiB decided: that much comment, and a film, a program or any data behind it was text.
        tails = {"bytes with NUL bytes": bytes(range(256)) * 4, "data without a NUL byte": NOISE,
                 "a program's header": ELF}
        for size in (64 * KIB, MIB):
            head = comment(size)
            self.assertTrue(product_drafts.is_text(head + b"int main(void) { return 0; }\n"))
            for name, tail in tails.items():
                with self.subTest(head=size, tail=name):
                    self.assertFalse(product_drafts.is_text(tail))
                    self.assertFalse(product_drafts.is_text(head + tail))
                    self.assertFalse(product_drafts.is_text(head + tail + head))

    def test_a_nul_byte_anywhere_is_binary(self):
        text = comment(3 * MIB)
        for at in (0, 100, 64 * KIB, 2 * MIB + 5, len(text)):
            with self.subTest(at=at):
                self.assertFalse(product_drafts.is_text(text[:at] + b"\0" + text[at:]))

    def test_the_control_bytes_are_those_below_a_space_that_text_is_not_written_with(self):
        written = bytes((7, 8, 9, 10, 11, 12, 13, 27))  # bell, backspace, tab, the line ends, form feed, escape
        self.assertTrue(product_drafts.is_text(written * 100))
        self.assertTrue(product_drafts.is_text(bytes(range(32, 256)) * 10))
        for value in set(range(1, 32)) - set(written):
            with self.subTest(value=value):
                self.assertTrue(product_drafts.is_text(b"a" * 98 + bytes([value]) * 2))
                self.assertFalse(product_drafts.is_text(b"a" * 97 + bytes([value]) * 3))

    def test_two_of_a_hundred_bytes_may_be_control_bytes_and_no_more(self):
        self.assertTrue(product_drafts.is_text(controlled(1000, 300, 20)))
        self.assertFalse(product_drafts.is_text(controlled(1000, 300, 21)))
        # A file of 64 KiB is one block: 2 % of it are 1,310.72 bytes.
        self.assertTrue(product_drafts.is_text(controlled(64 * KIB, 1000, 1310)))
        self.assertFalse(product_drafts.is_text(controlled(64 * KIB, 1000, 1311)))

    def test_the_share_is_a_block_s_of_64_kib_and_not_the_file_s(self):
        # In a file of 4 MiB, 1,311 control bytes are a 3,200th: it is the 64 KiB around them that they are 2 % of.
        size, start = 4 * MIB, 2 * MIB
        self.assertFalse(product_drafts.is_text(controlled(size, start + 100, 1311)))
        self.assertFalse(product_drafts.is_text(controlled(size, start + 64 * KIB - 1311, 1311)))
        # No smaller block either: as many control bytes as a block may hold, in one stretch, leave the file text.
        self.assertTrue(product_drafts.is_text(controlled(size, start + 100, 1310)))
        self.assertTrue(product_drafts.is_text(controlled(size, start + 64 * KIB - 1310, 1310)))

    def test_a_block_starts_at_every_half_block_so_none_is_split_between_two(self):
        # 656 control bytes before a multiple of 64 KiB and 655 behind it: half of them in each of two blocks that
        # start at such multiples, all of them in the block that starts half a block before.
        size, edge = 4 * MIB, 2 * MIB
        self.assertFalse(product_drafts.is_text(controlled(size, edge - 656, 1311)))
        self.assertTrue(product_drafts.is_text(controlled(size, edge - 655, 1310)))
        self.assertFalse(product_drafts.is_text(controlled(size, edge + 32 * KIB - 656, 1311)))

    def test_the_last_block_ends_with_the_file(self):
        # What follows the last whole half block is judged with the half block before it, never alone: one mark
        # of a file's end, as an old editor leaves it, does not make a long source file binary.
        self.assertTrue(product_drafts.is_text(comment(64 * KIB) + b"\x1a"))
        self.assertTrue(product_drafts.is_text(comment(MIB) + b"\x1a"))
        # 600 bytes behind a megabyte make a last block of 32 KiB and 600 bytes, of which 2 % are 667 bytes.
        self.assertTrue(product_drafts.is_text(comment(MIB) + b"\x01" * 600))
        self.assertFalse(product_drafts.is_text(comment(MIB) + b"\x01" * 700))


class DataTests(unittest.TestCase):
    def test_a_number_is_what_the_languages_write_as_one(self):
        # The characters of ``x = <text>;`` that are a number's: the three others are never data.
        cases = {"0": 1, "-7": 2, "+7": 2, "42u": 3, "42UL": 4, "1'000'000": 9, "1_000": 5, "3.14": 4, "3.14f": 5,
                 "1.": 2, "1.e5": 4, ".5": 2, ".5f": 3, "-.5e-3f": 7, "1e9": 3, "1E+9": 4, "2.5e-3": 6, "1e5f": 4,
                 "0x1F": 4, "0x1Fu": 5, "0xFFul": 6, "0xff": 4, "0xffL": 5, "0xf": 3, "0XdeadBEEF": 10,
                 "0xdead_beef": 11, "0x1'F": 5, "0b1010": 6, "0B1010u": 7, "0b10'10": 7, "10j": 3, "10n": 3, "1f": 2,
                 # Digits in a name, digits that a letter follows, a prefix without digits: no number.
                 "vec3": 0, "x1": 0, "a.b2": 0, "$1": 0, "_1": 0, "a1.5": 0, "12ab": 0, "7q": 0, "0xfq": 0, "0x1g": 0,
                 "0xZZ": 0, "0x": 0, "0b": 0, "0b12": 0, "1e": 0, "1e+": 0, "1__q": 0,
                 # Where a number ends inside a word: the part that is one.
                 "1.2.3": 3, "1..2": 2, "1'1'1q": 3, "0xF.F": 3}
        for text, data in cases.items():
            with self.subTest(text):
                self.assertEqual(product_drafts.literal_data("x = " + text + ";"), (data, len(text) + 3))

    def test_text_written_against_the_number_pattern_is_measured_in_one_pass(self):
        # A run of digits that a letter follows is no number, and the pattern once gave it up by trying every
        # split of it: 40,000 digits took most of a minute, a megabyte of them would have held a save for hours.
        # Each run here is one encoded run, so all of it is data and the line's three other characters are not.
        runs = {"digits and a letter": lambda size: "7" * size + "q",
                "hexadecimal digits and a letter": lambda size: "0x" + "f" * size + "q",
                "the digits of an exponent and a letter": lambda size: "1e+" + "7" * size + "q",
                "digit separators and a letter": lambda size: "1" + "_" * size + "q"}
        for name, run in runs.items():
            for size in (50_000, 200_000, 400_000):  # the shortest first: what is not linear fails there, and soon
                line = "x = " + run(size) + ";"
                seconds, measured = spent(product_drafts.literal_data, line)
                self.assertEqual(measured, (len(line) - 5, len(line) - 2), name)
                self.assertLess(seconds, SECONDS, "%s, %d characters" % (name, size))
                seconds, taken = spent(product_drafts.embedded, line.encode())
                self.assertTrue(taken, name)
                self.assertLess(seconds, SECONDS, "%s, %d characters" % (name, size))
        # The same inside a longer file: code, one such line of 200,000 digits, twenty of 20,000, and code again.
        # (In this test and after the lines above, so that a pattern that is not linear never gets here.)
        code = "float f(float u, float v) { return sqrt(u*u+v*v) / 2.0f - 0.5; }\n" * 1000
        lines = "    y = %sq;\n" % ("7" * 200_000) + "".join("    x[%d] = %sq;\n" % (index, "7" * 20_000)
                                                             for index in range(20))
        in_code, in_lines = product_drafts.literal_data(code), product_drafts.literal_data(lines)
        # Each run, and the twenty indexes; beside them a name, an equals sign and a semicolon in every line.
        self.assertEqual(in_lines, (200_001 + 20 * 20_001 + 30, 200_001 + 20 * 20_001 + 30 + 3 + 20 * 5))
        seconds, measured = spent(product_drafts.literal_data, code + lines + code)
        self.assertEqual(measured, (2 * in_code[0] + in_lines[0], 2 * in_code[1] + in_lines[1]))
        self.assertLess(seconds, SECONDS)
        seconds, taken = spent(product_drafts.embedded, (code + lines + code).encode())
        self.assertTrue(taken)
        self.assertLess(seconds, SECONDS)

    def test_a_file_is_judged_from_8192_characters_of_data_on(self):
        for characters in (8191, 8192):
            self.assertEqual(product_drafts.literal_data(numbers(characters)), (characters, characters))
        self.assertFalse(product_drafts.embedded(numbers(8191).encode()))
        self.assertTrue(product_drafts.embedded(numbers(8192).encode()))
        # The size is the data's and not the file's: the two tables again, each in a file of twice its length.
        self.assertFalse(product_drafts.embedded((numbers(8191) + "\n" + words(8190)).encode()))
        self.assertTrue(product_drafts.embedded((numbers(8192) + "\n" + words(8191)).encode()))

    def test_a_file_is_refused_when_more_than_half_of_it_is_data(self):
        table = numbers(15_000)
        for other, embedded in ((14_999, True), (15_000, False), (15_001, False)):
            with self.subTest(other=other):
                text = table + "\n" + words(other)
                self.assertEqual(product_drafts.literal_data(text), (15_000, 15_000 + other))
                self.assertEqual(product_drafts.embedded(text.encode()), embedded)
        # Far from the half, on both sides.
        self.assertTrue(product_drafts.embedded((table + "\n" + words(2_000)).encode()))
        self.assertFalse(product_drafts.embedded((table + "\n" + words(100_000)).encode()))

    def test_an_encoded_run_is_64_characters_that_hold_a_digit(self):
        def data(run):
            return product_drafts.literal_data('s = "' + run + '";')[0]
        self.assertEqual(data("a" * 62 + "7"), 0)  # 63 characters: a long name, a path
        self.assertEqual(data("a" * 63 + "7"), 64)
        self.assertEqual(data("a" * 640 + "7"), 641)
        self.assertEqual(data("a" * 64), 0)  # letters alone are a word, however long
        self.assertEqual(data("a" * 640), 0)
        self.assertEqual(data("QUJD+/==" * 8), 0)
        self.assertEqual(data("QUJ0+/==" * 8), 64)
        self.assertEqual(data("a" * 31 + " " + "a" * 31 + "7"), 0)  # two runs, each too short

    def test_escaped_bytes_are_data_from_four_in_a_row_on(self):
        def data(text):
            return product_drafts.literal_data('s = "' + text + '";')[0]
        self.assertEqual(data("\\x41\\x42\\x43"), 0)  # an escape or two in a string are code's own
        self.assertEqual(data("\\x41\\x42\\x43\\x44"), 16)
        self.assertEqual(data("\\101\\102\\103\\104"), 16)
        self.assertEqual(data("\\u0041\\u0042\\u0043"), 0)
        self.assertEqual(data("\\u0041\\x42\\103\\U00000044"), 24)

    def test_an_original_s_file_that_is_no_text_holds_no_table_to_compare_with(self):
        # The original's file at the path is binary: read as text it would seem to hold the whole table, twice.
        original = TABLE.encode() + b"\0" + TABLE.encode()
        self.assertFalse(product_drafts.is_text(original))
        self.assertTrue(product_drafts.embedded(TABLE.encode(), original))
        # The same bytes without the NUL byte are a text file that holds more of the table than the draft does.
        self.assertFalse(product_drafts.embedded(TABLE.encode(), original.replace(b"\0", b"\n")))


class OriginalTests(unittest.TestCase):
    """A small repository whose commit holds two sources, a table, a link to a source and a submodule's entry,
    and drafts that are its files."""
    FILES = {"src/a.c": "int a(void) { return 1; }\n", "src/b.c": "int b(void) { return 2; }\n",
             "assets/table.h": "static const int table[] = {1, 2, 3};\n"}

    def setUp(self):
        if not shutil.which("git"):
            self.skipTest("needs git")
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.repo, self.drafts = self.base / "repo", self.base / "drafts"
        for root in (self.repo, self.drafts):
            for name, text in self.FILES.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(text)
        os.symlink("a.c", self.repo / "src/alias.c")
        self.git("init", "--quiet", "--initial-branch=main")
        self.git("add", "--all")
        self.git("update-index", "--add", "--cacheinfo", "160000," + "12" * 20 + ",vendor/lib")
        self.git("-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid", "-c", "commit.gpgsign=false",
                 "commit", "--quiet", "--message", "The original")
        self.commit = self.git("rev-parse", "HEAD").decode().strip()
        self.original = product_drafts.Original(self.git, self.commit)
        self.held = stages.generated_files(self.drafts)

    def git(self, *arguments):
        return subprocess.run(["git", *arguments], cwd=self.repo, check=True, capture_output=True).stdout

    def found(self, **options):
        return product_drafts.problems(self.drafts, stages.generated_files(self.drafts), self.original, held=self.held,
                                       **options)

    def test_a_link_and_a_submodule_of_the_commit_are_no_files_of_the_original(self):
        listed = self.git("ls-tree", "-r", "--name-only", self.commit).decode().split()
        self.assertEqual(sorted(listed), ["assets/table.h", "src/a.c", "src/alias.c", "src/b.c", "vendor/lib"])
        self.assertEqual(self.original.names(), set(self.FILES))
        # What Git holds for a link is the text of the link: no file of the original's has those bytes there.
        self.assertFalse(self.original.same("src/alias.c", b"a.c"))
        self.assertIsNone(self.original.read("src/alias.c"))
        self.assertIsNone(self.original.read("vendor/lib"))
        # So a file that the drafts hold at such a path is a new file, which is any call's to add.
        (self.drafts / "src/alias.c").write_text("int alias(void) { return 1; }\n")
        self.assertEqual(self.found(unit={"src/a.c"}), {})

    def test_a_kept_path_is_no_other_unit_s(self):
        # A job keeps the original's file at a kept path whatever the drafts hold there, so what a call did to
        # such a draft changes no other unit's file.
        (self.drafts / "src/b.c").write_text("int b(void) { return 3; }\n")
        (self.drafts / "assets/table.h").unlink()
        self.assertEqual(self.found(unit={"src/a.c"}), {"product_other_unit": ["assets/table.h", "src/b.c"]})
        self.assertEqual(self.found(unit={"src/a.c"}, kept={"assets/table.h"}), {"product_other_unit": ["src/b.c"]})
        self.assertEqual(self.found(unit={"src/a.c"}, kept={"assets/table.h", "src/b.c"}), {})


def listing(root):
    """Everything below ``root``: a directory, a link with its text, a file with its bytes and its mode."""
    found = {}
    for directory, directories, files in os.walk(root):
        for name in (*directories, *files):
            path = Path(directory) / name
            found[path.relative_to(root).as_posix()] = (
                ("link", os.readlink(path)) if path.is_symlink() else ("directory",) if path.is_dir()
                else ("file", path.read_bytes(), path.stat().st_mode & 0o777))
    return found


class HealTests(unittest.TestCase):
    """heal_kept between two directories, a job's worktree and an author's drafts, that hold the same three
    files, beside a third directory that is neither's."""
    FILES = {"assets/font.bin": (b"FONT\0\x01\x02" * 100, 0o644), "assets/tool": (b"#!/bin/sh\nexit 0\n", 0o755),
             "render.sh": (b"#!/bin/sh\nexec assets/tool\n", 0o755)}
    KEPT = {"assets/font.bin", "assets/tool"}

    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.worktree, self.drafts, self.outside = (self.base / name for name in ("worktree", "drafts", "outside"))
        for root in (self.worktree, self.drafts):
            for name, (content, mode) in self.FILES.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_bytes(content)
                (root / name).chmod(mode)
        self.outside.mkdir()
        (self.outside / "font.bin").write_bytes(b"a file of the account's, outside every workspace\n")
        self.original = listing(self.worktree)

    def heal(self, kept=KEPT, worktree=None):
        """What heal_kept answers for the drafts and the worktree (``worktree``: another directory as the job's)."""
        healed = product_steps.heal_kept(SimpleNamespace(worktree=worktree or self.worktree), self.drafts, kept)
        self.assertEqual(listing(self.worktree), self.original)  # the worktree is read, never written
        return healed

    def test_drafts_that_hold_the_kept_files_as_the_worktree_does_are_left(self):
        before = {name: (self.drafts / name).stat().st_ino for name in self.FILES}
        self.assertEqual(self.heal(), [])
        self.assertEqual({name: (self.drafts / name).stat().st_ino for name in self.FILES}, before)

    def test_a_changed_and_a_removed_file_are_put_back_and_no_other(self):
        (self.drafts / "assets/font.bin").write_bytes(b"changed\n")
        (self.drafts / "assets/tool").unlink()
        (self.drafts / "render.sh").write_bytes(b"#!/bin/sh\n")  # no kept file: the call's own to change
        (self.drafts / "absent.bin").write_bytes(b"kept, and the worktree holds no such file\n")
        self.assertEqual(self.heal(self.KEPT | {"absent.bin", "assets"}), ["assets/font.bin", "assets/tool"])
        self.assertEqual(listing(self.drafts), {**self.original, "render.sh": ("file", b"#!/bin/sh\n", 0o755),
                                                "absent.bin": ("file", b"kept, and the worktree holds no such file\n",
                                                               (self.drafts / "absent.bin").stat().st_mode & 0o777)})
        self.assertEqual(self.heal(), [])
        # With the directories that are missing on the way.
        shutil.rmtree(self.drafts / "assets")
        self.assertEqual(self.heal(), ["assets/font.bin", "assets/tool"])
        self.assertEqual({name: listing(self.drafts)[name] for name in ("assets", *self.KEPT)},
                         {name: self.original[name] for name in ("assets", *self.KEPT)})

    def test_a_mode_that_changed_alone_is_put_back(self):
        (self.drafts / "assets/tool").chmod(0o644)  # the kept program without its bit
        self.assertEqual(self.heal(), ["assets/tool"])
        self.assertEqual((self.drafts / "assets/tool").stat().st_mode & 0o777, 0o755)
        (self.drafts / "assets/font.bin").chmod(0o755)
        self.assertEqual(self.heal(), ["assets/font.bin"])
        self.assertEqual(listing(self.drafts), self.original)
        self.assertEqual(self.heal(), [])

    def test_nothing_is_healed_below_a_directory_that_is_a_link_out_of_the_workspace(self):
        # The drafts' directory of the kept files is a link to a directory outside that holds a file of the same
        # name: that file was replaced by the original's, and the second kept file was made beside it.
        shutil.rmtree(self.drafts / "assets")
        os.symlink(self.outside, self.drafts / "assets")
        outside, drafts = listing(self.outside), listing(self.drafts)
        self.assertEqual(self.heal(), [])
        self.assertEqual(listing(self.outside), outside)
        self.assertEqual(listing(self.drafts), drafts)
        self.assertEqual(sorted(outside), ["font.bin"])

    def test_nothing_is_healed_below_a_link_to_a_directory_of_the_workspace_or_to_nothing(self):
        shutil.rmtree(self.drafts / "assets")
        (self.drafts / "other").mkdir()
        (self.drafts / "other/font.bin").write_bytes(b"a draft of another name\n")
        for text in ("other", str(self.drafts / "other"), "nowhere", str(self.base / "nowhere")):
            with self.subTest(link=text):
                os.symlink(text, self.drafts / "assets")
                drafts = listing(self.drafts)
                self.assertEqual(self.heal(), [])
                self.assertEqual(listing(self.drafts), drafts)
                self.assertFalse((self.base / "nowhere").exists())
                (self.drafts / "assets").unlink()

    def test_a_link_further_up_stops_its_own_paths_and_no_others(self):
        kept = self.KEPT | {"assets/fonts/title/regular.ttf"}
        for root in (self.worktree, self.drafts):
            (root / "assets/fonts/title").mkdir(parents=True)
            (root / "assets/fonts/title/regular.ttf").write_bytes(b"TITLE\0")
        self.original = listing(self.worktree)
        (self.outside / "title").mkdir()
        (self.outside / "title/regular.ttf").write_bytes(b"outside\n")
        shutil.rmtree(self.drafts / "assets/fonts")
        os.symlink(self.outside, self.drafts / "assets/fonts")
        (self.drafts / "assets/font.bin").write_bytes(b"changed\n")
        outside = listing(self.outside)
        self.assertEqual(self.heal(kept), ["assets/font.bin"])
        self.assertEqual(listing(self.outside), outside)
        self.assertTrue((self.drafts / "assets/fonts").is_symlink())
        self.assertEqual((self.drafts / "assets/font.bin").read_bytes(), self.FILES["assets/font.bin"][0])

    def test_nothing_is_healed_below_what_is_no_directory(self):
        shutil.rmtree(self.drafts / "assets")
        (self.drafts / "assets").write_bytes(b"a file where the directory was\n")
        drafts = listing(self.drafts)
        self.assertEqual(self.heal(), [])
        self.assertEqual(listing(self.drafts), drafts)

    def test_a_link_at_the_path_is_replaced_and_what_it_names_is_not_touched(self):
        (self.outside / "directory").mkdir()
        outside = listing(self.outside)
        for text in (str(self.outside / "font.bin"), str(self.outside / "directory"), "nowhere",
                     str(self.worktree / "assets/font.bin")):
            with self.subTest(link=text):
                (self.drafts / "assets/font.bin").unlink()
                os.symlink(text, self.drafts / "assets/font.bin")
                self.assertEqual(self.heal(), ["assets/font.bin"])
                self.assertEqual(listing(self.drafts), self.original)
                self.assertEqual(listing(self.outside), outside)
                self.assertFalse((self.drafts / "assets/nowhere").exists())

    def test_a_file_with_a_second_name_elsewhere_is_replaced_and_not_written_in_place(self):
        (self.drafts / "assets/font.bin").unlink()
        try:
            os.link(self.outside / "font.bin", self.drafts / "assets/font.bin")
        except OSError as error:
            self.skipTest("needs a second name of a file: " + str(error))
        outside = listing(self.outside)
        self.assertEqual(self.heal(), ["assets/font.bin"])
        self.assertEqual(listing(self.outside), outside)
        self.assertEqual((self.outside / "font.bin").stat().st_nlink, 1)
        self.assertEqual(listing(self.drafts), self.original)

    def test_a_directory_at_the_path_is_left_and_nothing_is_put_into_it(self):
        (self.drafts / "assets/font.bin").unlink()
        (self.drafts / "assets/font.bin").mkdir()
        (self.drafts / "assets/font.bin/part").write_bytes(b"a draft\n")
        (self.drafts / "assets/tool").write_bytes(b"changed\n")
        drafts = listing(self.drafts)
        self.assertEqual(self.heal(), ["assets/tool"])
        self.assertEqual(listing(self.drafts), {**drafts, "assets/tool": self.original["assets/tool"]})

    def test_a_kept_file_that_the_worktree_holds_below_a_link_is_not_read(self):
        # Git tracks no file below a link, so the worktree holds none there; what stands behind one is not the job's.
        elsewhere = self.base / "elsewhere"
        shutil.copytree(self.worktree, elsewhere)
        shutil.rmtree(elsewhere / "assets")
        os.symlink(self.outside, elsewhere / "assets")
        drafts = listing(self.drafts)
        self.assertEqual(self.heal(worktree=elsewhere), [])
        self.assertEqual(listing(self.drafts), drafts)

    def test_a_name_that_leads_out_of_the_workspace_is_left(self):
        # (No kept path is such a name: they are files Git tracks. The two directories here are not side by side,
        # so the name would lead to two different places.)
        deep = self.base / "job" / "worktree"
        shutil.copytree(self.worktree, deep)
        (self.base / "job/stray.bin").write_bytes(b"beside the worktree\n")
        names = {"../stray.bin", "assets/../../stray.bin", str(self.base / "job/stray.bin"), ""}
        self.assertEqual(self.heal(names, worktree=deep), [])
        self.assertFalse((self.base / "stray.bin").exists())
        self.assertEqual(listing(self.drafts), self.original)


if __name__ == "__main__":
    unittest.main()
