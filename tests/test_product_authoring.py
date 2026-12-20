# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What an author of a product job starts from, is told and is held to.

A product job's contract is what its render commands write. Its first candidate is the original's
own files (start_from_original), each author call makes one unit of them smaller in place, and a
save refuses four things beside what every job refuses (product_drafts): a change outside the
call's unit, a file that is not text, a text file that is mostly literal data, a unit whose files
hold more information than the original's. The author reads a prompt and a contract of its own,
and a feedback that names its unit.

- Rules: the measures and the refusals, on files of the sample project.
- Integration: rewrite.integrate with ``product`` on a copy of the sample project.
- Job: the tool and the save on a frozen job whose configuration holds ``product`` (the key is what
  makes a job a product job for these steps; the fixture's project and its frozen checks are an
  ordinary job's, so nothing here seals or validates a checkpoint of a product job).
- Group: a layer of units reduced at once, on a real product job of the sample film (the fixture of
  tests/product_film.py), and once in a job that is no product job.
- Told: the prompt, the contract and the feedback, and that no other job reads a word of them.
"""
import base64
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import product_sample
import test_next_candidates as candidates
import product_film as film
import test_product_runs as render_tests
from nanolize import job_tools, product_drafts, prompts, rewrite
from nanolize import rewrite_stages as stages
from nanolize.job_tools import authoring, ledger, product_steps

PNG = b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR\0\0\0\x01\0\0\0\x01\x08\x02\0\0\0\x90wS\xde"
ELF = b"\x7fELF\x02\x01\x01\0" + b"\0" * 56
# A frame handed in as text: a C table of hexadecimal bytes, well over the size a product job takes.
TABLE = ("static const unsigned char frame[] = {\n"
         + ",\n".join(", ".join("0x%02x" % ((row * column) % 256) for column in range(16)) for row in range(400))
         + "};\n")
# A rendered film, as far as its bytes go: the head of an mp4 file and ten thousand bytes of what follows one.
FILM = b"\0\0\0 ftypisom\0\0\x02\0isomiso2avc1mp41\0\0\0\x08free" + bytes(range(256)) * 40
# Thirty-two thousand bytes that nothing computes (a render's, as far as a rule can tell), written with sixteen
# letters: no digit, no run of sixty-four characters, nothing a rule that knows ways of writing data finds.
LETTERS = "".join(chr(97 + (byte >> 4)) + chr(97 + (byte & 15)) for number in range(1000)
                  for byte in hashlib.sha256(str(number).encode()).digest())
WORDS = "".join("/* " + LETTERS[start:start + 60] + " */\n" for start in range(0, len(LETTERS), 60))
BLOCK = {"kind": "video", "commands": [{"id": "film", "tier": "full", "argv": ["./render.sh"],
                                        "outputs": ["out/film-64.mp4"], "timeout": 120}]}


def feedback_note(entry="author.product.feedback"):
    """The note of a product job's feedback as the author of a job that compares exactly reads it (every job of
    this module is one): the entry, with what the job counted of the code that did not run
    (author.product.feedback.unrun) and what such a job's comparison leaves under match
    (author.product.feedback.match) in the entry's places for them."""
    return prompts.render(entry, unrun=prompts.text("author.product.feedback.unrun"),
                          match=prompts.text("author.product.feedback.match"))


def git_of(repository):
    return lambda *arguments: subprocess.run(["git", *arguments], cwd=repository, check=True,
                                             capture_output=True).stdout


class Sample(unittest.TestCase):
    """A copy of the sample project in a repository of its own (``self.repo``, ``self.commit``) and
    the drafts an author would hand in (``self.drafts``: the files the render reads)."""

    def setUp(self):
        if not shutil.which("git"):
            self.skipTest("needs git")
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.repo, self.drafts = self.base / "repo", self.base / "drafts"
        self.commit = product_sample.project(self.repo)
        self.original = product_drafts.Original(git_of(self.repo), self.commit)
        for name in product_sample.USED:
            (self.drafts / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(self.repo / name, self.drafts / name)
        self.held = stages.generated_files(self.drafts)
        self.unit = {"src/scene_a.c"}

    def write(self, name, content):
        path = self.drafts / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content if isinstance(content, bytes) else content.encode())

    def found(self, **options):
        options.setdefault("held", self.held)
        return product_drafts.problems(self.drafts, stages.generated_files(self.drafts), self.original, **options)


class RulesTests(Sample):
    def test_text_is_told_by_its_bytes_and_not_by_a_name_or_an_encoding(self):
        self.assertTrue(product_drafts.is_text(b"int main(void) { return 0; }\n"))
        self.assertTrue(product_drafts.is_text(b""))
        self.assertTrue(product_drafts.is_text("// caf\xe9 in a legacy encoding\nint x;\n".encode("latin-1")))
        for content in (PNG, ELF, b"RIFF\x24\x08\0\0WAVEfmt \x10\0\0\0", bytes(range(256)) * 4):
            self.assertFalse(product_drafts.is_text(content))

    def test_literal_data_is_numbers_tables_encoded_text_and_escaped_bytes(self):
        data, total = product_drafts.literal_data("x = vec3(1.0, 2.5e-3, .5f) + a1 - b.c2 * 0x1F; y[3] = -7;")
        self.assertEqual((data, total), (21, 44))  # the digits inside a1, c2 and vec3 are names
        code = "float f(float u, float v) { return sqrt(u*u+v*v) / 2.0f - 0.5; }\n" * 300
        self.assertLess(product_drafts.literal_data(code)[0], product_drafts.literal_data(code)[1] * 0.2)
        self.assertFalse(product_drafts.embedded(code.encode()))
        for text in (TABLE, 'const char *clip = "' + "QUJD0123abcd+/==" * 1000 + '";\n',
                     'char *s = "' + "\\x12\\x34\\xff\\000" * 2000 + '";\n',
                     "int t[] = {" + ",".join("1" for _ in range(9000)) + "};\n",
                     "P3\n64 32\n255\n" + " ".join(str(value % 256) for value in range(64 * 32 * 3)) + "\n"):
            data, total = product_drafts.literal_data(text)
            self.assertGreater(data, total * 0.9, text[:40])
            self.assertTrue(product_drafts.embedded(text.encode()), text[:40])
        # Below the size, a table is code's own constants.
        small = "int t[] = {" + ",".join(str(value) for value in range(200)) + "};\n"
        self.assertFalse(product_drafts.embedded(small.encode()))
        # The size is the data's, not the file's: a short table in a long file of little else is no hand-in of data.
        sparse = "int t[] = {" + ", ".join(str(value) for value in range(700)) + "};\n" + "\n" * 9000
        data, total = product_drafts.literal_data(sparse)
        self.assertTrue(data > total * 0.9 and data < product_drafts.DATA_CHARACTERS < len(sparse))
        self.assertFalse(product_drafts.embedded(sparse.encode()))

    def test_a_table_the_original_holds_may_stay_or_shrink_and_may_not_grow(self):
        self.assertFalse(product_drafts.embedded(TABLE.encode(), TABLE.encode()))
        self.assertFalse(product_drafts.embedded(TABLE.encode()[:30000], TABLE.encode()))  # cut: less data than before
        self.assertTrue(product_drafts.embedded(TABLE.encode(), TABLE.encode()[:30000]))  # grown
        self.assertTrue(product_drafts.embedded(TABLE.encode(), PNG))  # the original's file there was no text

    def test_the_original_is_read_from_its_commit_and_never_from_a_tree(self):
        self.assertEqual(self.original.names(), set(product_sample.USED) | set(product_sample.UNUSED))
        scene = (self.repo / "src/scene_a.c").read_bytes()
        self.assertTrue(self.original.same("src/scene_a.c", scene))
        self.assertFalse(self.original.same("src/scene_a.c", scene + b"\n"))
        self.assertFalse(self.original.same("src/scene_b.c", scene))
        self.assertFalse(self.original.same("src/new.c", scene))
        (self.repo / "src/scene_a.c").write_text("changed in the tree\n")  # the commit is what is read
        self.assertEqual(self.original.read("src/scene_a.c"), scene)
        self.assertIsNone(self.original.read("src/new.c"))
        # Also once the repository's head is a later commit (a job's worktree holds its candidates' commits).
        for arguments in (("add", "--all"), ("-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid",
                                             "commit", "--quiet", "--message", "A candidate")):
            subprocess.run(["git", *arguments], cwd=self.repo, check=True, capture_output=True)
        later = product_drafts.Original(git_of(self.repo), self.commit)
        self.assertEqual(later.read("src/scene_a.c"), scene)
        self.assertTrue(later.same("src/scene_a.c", scene))
        self.assertFalse(later.same("src/scene_a.c", b"changed in the tree\n"))
        # A project in a directory of its repository: paths are the project's own.
        inner = product_drafts.Original(git_of(self.repo), self.commit, "src")
        self.assertEqual(inner.names(), {"common.h", "scene_a.c", "scene_b.c", "unused_backend.c"})
        self.assertTrue(inner.same("scene_a.c", scene))

    def test_unchanged_drafts_and_a_reduction_of_the_call_s_own_unit_are_taken(self):
        self.assertEqual(self.found(unit=self.unit), {})
        self.write("src/scene_a.c", self.drafts.joinpath("src/scene_a.c").read_text() + "/* smaller */\n")
        self.write("src/scene_a_parts.h", "static int parts(void) { return 1; }\n")  # a new file is any call's to add
        self.assertEqual(self.found(unit=self.unit), {})

    def test_a_change_or_a_removal_outside_the_unit_is_another_unit_s(self):
        (self.drafts / "src/scene_b.c").write_text("int main(void) { return 0; }\n")
        (self.drafts / "tools/score.py").unlink()
        self.assertEqual(self.found(unit=self.unit), {"product_other_unit": ["src/scene_b.c", "tools/score.py"]})
        # Drafts that are no author call's (a merge, a restore, the first candidate) have no unit.
        self.assertEqual(self.found(), {})
        self.assertEqual(self.found(unit=self.unit | {"src/scene_b.c", "tools/score.py"}), {})

    def test_a_file_the_original_does_not_hold_is_any_call_s_to_change(self):
        self.write("src/shared_parts.h", "static int parts(void) { return 1; }\n")  # added by an earlier call
        self.held = stages.generated_files(self.drafts)
        self.write("src/shared_parts.h", "static int parts(void) { return 2; }\n")
        self.assertEqual(self.found(unit=self.unit), {})
        (self.drafts / "src/shared_parts.h").unlink()
        self.assertEqual(self.found(unit=self.unit), {})

    def test_a_file_that_is_not_text_is_refused_unless_it_is_the_original_s(self):
        self.write("out/frame-0001.png", PNG)
        self.write("build/scene_a.bin", ELF)
        self.write("src/scene_a.c", self.drafts.joinpath("src/scene_a.c").read_bytes() + b"\0")
        self.assertEqual(self.found(unit=self.unit),
                         {"product_binary_file": ["build/scene_a.bin", "out/frame-0001.png", "src/scene_a.c"]})
        # The same bytes at the same path in the original's commit: the project's own file.
        (self.repo / "assets").mkdir()
        (self.repo / "assets/logo.png").write_bytes(PNG)
        subprocess.run(["git", "add", "--all"], cwd=self.repo, check=True)
        subprocess.run(["git", "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid", "commit",
                        "--quiet", "--message", "A logo"], cwd=self.repo, check=True)
        commit = git_of(self.repo)("rev-parse", "HEAD").decode().strip()
        original = product_drafts.Original(git_of(self.repo), commit)
        shutil.rmtree(self.drafts / "out")
        shutil.rmtree(self.drafts / "build")
        shutil.copy2(self.repo / "src/scene_a.c", self.drafts / "src/scene_a.c")
        self.write("assets/logo.png", PNG)
        files = stages.generated_files(self.drafts)
        self.assertEqual(product_drafts.problems(self.drafts, files, original, held=self.held), {})
        self.write("assets/logo-copy.png", PNG)  # the same bytes at another path are no file of the original
        self.assertEqual(product_drafts.problems(self.drafts, stages.generated_files(self.drafts), original, held=self.held),
                         {"product_binary_file": ["assets/logo-copy.png"]})

    def test_a_text_file_that_is_mostly_data_is_refused(self):
        self.write("src/frames.h", TABLE)
        self.write("src/scene_a.c", self.drafts.joinpath("src/scene_a.c").read_text() + TABLE)
        self.assertEqual(self.found(unit=self.unit), {"product_embedded_data": ["src/frames.h", "src/scene_a.c"]})

    def test_a_kept_path_is_not_judged_and_what_a_candidate_held_is_not_read_again(self):
        self.write("fonts/title.ttf", PNG)
        self.assertEqual(self.found(kept={"fonts/title.ttf"}), {})
        self.write("src/frames.h", TABLE)
        self.assertEqual(self.found(held=stages.generated_files(self.drafts)), {})  # taken into a candidate before


    def test_a_file_another_unit_s_call_added_is_that_unit_s(self):
        self.write("src/scene_b_parts.h", "static int parts(void) { return 1; }\n")  # added by a call for scene b
        self.held = stages.generated_files(self.drafts)
        self.write("src/scene_b_parts.h", "static int parts(void) { return 2; }\n")
        added = {"src/scene_b_parts.h": "scene_b"}
        self.assertEqual(self.found(unit=self.unit, added=added), {"product_other_unit": ["src/scene_b_parts.h"]})
        self.assertEqual(self.found(unit=self.unit | {"src/scene_b_parts.h"}, added=added), {})  # the call's own unit's
        (self.drafts / "src/scene_b_parts.h").unlink()
        self.assertEqual(self.found(unit=self.unit, added=added), {"product_other_unit": ["src/scene_b_parts.h"]})

    def test_a_mode_alone_is_a_change_of_a_file(self):
        modes = lambda: {name: (self.drafts / name).stat().st_mode & 0o777 for name in stages.generated_files(self.drafts)}
        held = modes()
        self.assertEqual(self.found(unit=self.unit, modes=modes(), held_modes=held), {})
        (self.drafts / "src/scene_b.c").chmod(held["src/scene_b.c"] | 0o111)
        (self.drafts / "render.sh").chmod(held["render.sh"] ^ 0o100)
        self.assertEqual(product_drafts.changed(stages.generated_files(self.drafts), self.held, modes(), held),
                         (["render.sh", "src/scene_b.c"], []))
        self.assertEqual(self.found(unit=self.unit, modes=modes(), held_modes=held),
                         {"product_other_unit": ["render.sh", "src/scene_b.c"]})
        self.assertEqual(self.found(unit=self.unit), {})  # (who gives no modes compares bytes, as before)
        (self.drafts / "src/scene_b.c").chmod(held["src/scene_b.c"])
        (self.drafts / "render.sh").chmod(held["render.sh"])
        (self.drafts / "src/scene_a.c").chmod(0o755)  # the call's own file
        self.assertEqual(self.found(unit=self.unit, modes=modes(), held_modes=held), {})

    def test_a_file_of_the_candidate_that_the_drafts_still_hold_is_not_removed(self):
        # The rules are given the files that would become the candidate: a path the candidate's archive holds
        # and they do not (a file of the original that other tools obey, which no candidate takes from the
        # drafts; what a build left at the top) is there, and nobody removed it.
        files = {name: digest for name, digest in self.held.items() if name != "tools/score.py"}
        self.assertEqual(product_drafts.problems(self.drafts, files, self.original, held=self.held, unit=self.unit), {})
        (self.drafts / "tools/score.py").unlink()
        self.assertEqual(product_drafts.problems(self.drafts, files, self.original, held=self.held, unit=self.unit),
                         {"product_other_unit": ["tools/score.py"]})

    def test_the_files_a_save_would_make_the_candidate_s_are_not_what_a_build_left_or_a_tool_obeys(self):
        for name, content in (("build/scene_a", ELF), ("src/build/scene_a.o", ELF), ("vendor/stb.h", "#define STB 1\n"),
                              (".github/workflows/render.yml", "on: push\n"), (rewrite.REPORT_MAPPING, "{}\n"),
                              ("dist/film.tar", b"tar"), ("src/scene_a_parts.h", "int parts;\n")):
            self.write(name, content)
        (self.drafts / "src/latest.c").symlink_to("scene_a.c")
        found = product_steps.candidate_files(self.drafts)
        self.assertEqual(set(found), set(product_sample.USED) | {"src/build/scene_a.o", "vendor/stb.h", "src/scene_a_parts.h"})
        self.assertEqual(found["src/scene_a.c"], hashlib.sha256((self.drafts / "src/scene_a.c").read_bytes()).hexdigest())

    def test_information_is_what_does_not_compress_in_whatever_it_is_written(self):
        raw = bytes(int(LETTERS[index:index + 2].translate(str.maketrans("abcdefghijklmnop", "0123456789abcdef")), 16)
                    for index in range(0, len(LETTERS), 2))
        code = (self.repo / "src/scene_a.c").read_bytes()
        self.assertLess(product_drafts.information([code]), len(code))
        self.assertLess(product_drafts.information([code * 40]), 2 * len(code))  # said again is said once
        forms = {"the bytes": [raw], "letters": [LETTERS.encode()], "words in comments": [WORDS.encode()],
                 "base64": [base64.b64encode(raw)], "hexadecimal": [raw.hex().encode()],
                 "split in forty": [WORDS.encode()[start:start + 1900] for start in range(0, len(WORDS), 1900)],
                 "behind a long comment": [b"/* a line of comment */\n" * 4000, WORDS.encode()],
                 "between the lines of code": [line + b"\n" + WORDS.encode()[index * 66:index * 66 + 66]
                                               for index, line in enumerate(code.split(b"\n") * 30)]}
        for name, parts in forms.items():
            with self.subTest(name):
                self.assertGreater(product_drafts.information(parts), 0.9 * len(raw))
        self.assertEqual(product_drafts.information([b"ab", b"cd"]), product_drafts.information([b"abcd"]))

    def test_a_unit_and_all_files_together_may_hold_what_the_original_s_hold_and_an_allowance(self):
        units = {"scene_a": {"src/scene_a.c"}, "scene_b": {"src/scene_b.c"}, "absent": {"src/none.c"}}
        measured = lambda added=None, kept=(): product_drafts.unit_information(
            self.drafts, stages.generated_files(self.drafts), units, added, kept)
        before = measured()
        self.assertEqual(set(before), {"scene_a", "scene_b", "absent", product_drafts.WHOLE})
        self.assertEqual(before["absent"], product_drafts.information([]))
        self.assertGreater(before[product_drafts.WHOLE], before["scene_a"])
        self.assertEqual(product_drafts.grown(before, before), {})
        # A small file a call adds and nothing taken out (a call that folds two copies into one adds a line and
        # can leave files that compress to a few bytes more): the unit and all files together are within the
        # allowance, and each is held to what it held and the allowance, no more.
        self.write("src/scene_a_parts.h", "static int parts(void) { return 1; }\n")
        now = measured({"src/scene_a_parts.h": "scene_a"})
        self.assertGreater(now[product_drafts.WHOLE], before[product_drafts.WHOLE])
        self.assertEqual(product_drafts.grown(now, before), {})
        self.assertEqual(product_drafts.grown(now, before, allowance=0),
                         {"scene_a": (now["scene_a"], before["scene_a"]),
                          product_drafts.WHOLE: (now[product_drafts.WHOLE], before[product_drafts.WHOLE])})
        at_most = {**before, product_drafts.WHOLE: now[product_drafts.WHOLE] - product_drafts.ALLOWANCE}
        self.assertEqual(product_drafts.grown(now, at_most), {})  # exactly the allowance more is taken
        self.assertEqual(product_drafts.grown(now, {**at_most, product_drafts.WHOLE: at_most[product_drafts.WHOLE] - 1}),
                         {product_drafts.WHOLE: (now[product_drafts.WHOLE], now[product_drafts.WHOLE] - 1)})
        # With a reduction (the unit without its opening comment) both hold less than they did.
        scene = (self.drafts / "src/scene_a.c").read_text()
        self.write("src/scene_a.c", scene[scene.index("#include"):])
        self.assertEqual(product_drafts.grown(measured({"src/scene_a_parts.h": "scene_a"}), before, allowance=0), {})
        # What is stored counts for the unit of the call that added it, and for the whole.
        self.write("src/film.h", WORDS)
        now = measured({"src/scene_a_parts.h": "scene_a", "src/film.h": "scene_a"})
        over = product_drafts.grown(now, before)
        self.assertEqual(set(over), {"scene_a", product_drafts.WHOLE})
        self.assertEqual(over["scene_a"], (now["scene_a"], before["scene_a"] + product_drafts.ALLOWANCE))
        self.assertGreater(now["scene_a"], before["scene_a"] + 30000)
        self.assertEqual(product_drafts.grew(31000, 3048), "its files hold 31,000 bytes of information, and may hold 3,048")
        # A file no unit's call added counts for the whole alone, and a kept file for nothing.
        self.assertEqual(set(product_drafts.grown(measured(), before)), {product_drafts.WHOLE})
        self.assertEqual(product_drafts.grown(measured(kept={"src/film.h"}), before), {})
        # The room another unit made is not this unit's: the whole may hold less and the unit is still over.
        roomy = {**before, product_drafts.WHOLE: before[product_drafts.WHOLE] + 100000}
        self.assertEqual(set(product_drafts.grown(now, roomy)), {"scene_a"})
        # A unit the figures do not name is not judged.
        self.assertEqual(set(product_drafts.grown({**now, "new unit": 10 ** 6}, before)), {"scene_a", product_drafts.WHOLE})


class IntegrationTests(Sample):
    """rewrite.integrate with ``product``: the repository is the candidate's worktree."""

    def integrate(self, product=True, carried=(), unit=None, built=True, **more):
        options = {"product": {"original": self.original, "held": self.held, "unit": unit, **more}} if product else {}
        # (The files a job keeps are among the verifier's own: the seal protects them.)
        return rewrite.integrate(self.drafts, self.repo, list(carried), carried=carried, restore=False, built=built,
                                 **options)

    def refused(self, **options):
        with self.assertRaises(rewrite.GeneratedOutputRejected) as refused:
            self.integrate(**options)
        return refused.exception

    def test_the_original_s_files_and_a_reduction_become_the_candidate(self):
        self.integrate()
        self.assertEqual({path.relative_to(self.repo).as_posix() for path in self.repo.rglob("*")
                          if path.is_file() and ".git" not in path.relative_to(self.repo).parts[:1]},
                         # What the render never reads is gone, the ignore rules too: nothing is the verifier's.
                         set(product_sample.USED))
        self.write("src/scene_a.c", self.drafts.joinpath("src/scene_a.c").read_text() + "/* smaller */\n")
        self.integrate(unit=self.unit)
        self.assertEqual((self.repo / "src/scene_a.c").read_bytes(), (self.drafts / "src/scene_a.c").read_bytes())

    def test_each_refusal_names_its_files_and_says_what_to_do(self):
        (self.drafts / "src/scene_b.c").write_text("int main(void) { return 0; }\n")
        refused = self.refused(unit=self.unit)
        self.assertEqual(refused.reasons, {"product_other_unit": ["src/scene_b.c"]})
        self.assertIn(prompts.text("shared.rejection.product_other_unit") + ": src/scene_b.c", str(refused))
        shutil.copy2(self.repo / "src/scene_b.c", self.drafts / "src/scene_b.c")
        self.write("src/frame.png", PNG)
        self.write("src/frames.h", TABLE)
        refused = self.refused(unit=self.unit)
        self.assertEqual(refused.reasons, {"product_binary_file": ["src/frame.png"], "product_embedded_data": ["src/frames.h"]})
        for name in ("product_binary_file", "product_embedded_data"):
            self.assertIn(prompts.text("shared.rejection." + name), str(refused))
        # Nothing of the candidate changed.
        self.assertEqual(git_of(self.repo)("status", "--porcelain").decode().strip(), "")

    def test_the_ways_a_finished_render_was_carried_into_a_candidate_are_refused(self):
        # What a review of the renders showed a candidate could bring along instead of computing it: the film
        # under another name, a second name of a file (a hard link), the film's bytes reversed, a compiled scene
        # program compressed beside a source that no longer computes anything; and the film written as text.
        hollow = "int main(void) { return 0; }\n"
        cases = {
            "the film under another name": ({"assets/intro.dat": FILM}, {"product_binary_file": ["assets/intro.dat"]}),
            "the film's bytes reversed": ({"assets/intro.rev": FILM[::-1]}, {"product_binary_file": ["assets/intro.rev"]}),
            "a compiled program, compressed, and its source hollowed out": (
                {"src/scene_a.bin.gz": gzip.compress(ELF + bytes(4000)), "src/scene_a.c": hollow},
                {"product_binary_file": ["src/scene_a.bin.gz"]}),
            "the film as base64 text": ({"src/film.inc": 'static const char *film = "' + base64.b64encode(FILM).decode() + '";\n'},
                                        {"product_embedded_data": ["src/film.inc"]}),
            "the film as a table of bytes": ({"src/scene_a.c": "static const unsigned char film[] = {"
                                              + ",".join(str(byte) for byte in FILM) + "};\n" + hollow},
                                             {"product_embedded_data": ["src/scene_a.c"]}),
        }
        clean = {name: (self.drafts / name).read_bytes() for name in product_sample.USED}
        for name, (files, reasons) in cases.items():
            with self.subTest(name):
                for path, content in files.items():
                    self.write(path, content)
                self.assertEqual(self.refused(unit=self.unit).reasons, reasons)
                for path in files:
                    (self.drafts / path).unlink()
                for path, content in clean.items():
                    self.write(path, content)
        os.link(self.drafts / "src/scene_a.c", self.drafts / "src/scene_a_again.c")
        self.assertEqual(self.refused(unit=self.unit).reasons, {"linked_file": ["src/scene_a.c", "src/scene_a_again.c"]})
        (self.drafts / "src/scene_a_again.c").unlink()
        self.integrate(unit=self.unit)  # and the drafts without any of it are taken
        self.assertEqual({name: (self.repo / name).read_bytes() for name in product_sample.USED}, clean)

    def test_a_draft_in_a_directory_no_size_counts_is_refused(self):
        # Every measurement of a candidate's size passes over what lies under vendor, build, dist, env or target
        # (below the top) as if it were not there: code handed in there would be a candidate's uncounted part.
        for name in ("vendor/big.c", "src/vendor/scene_a_copy.c", "tools/dist/score.py"):
            with self.subTest(name=name):
                self.write(name, (self.drafts / "src/scene_a.c").read_text())
                self.assertEqual(self.refused(unit=self.unit).reasons, {"unmeasured": [name]})
                (self.drafts / name).unlink()
        self.integrate(unit=self.unit)

    def test_a_compiled_file_is_refused_as_one(self):
        self.write("build/scene_a", ELF)  # (a build directory at the top is left out of every candidate)
        self.write("src/objects/scene_a.o", ELF)
        self.assertEqual(self.refused(unit=self.unit).reasons, {"compiled_file": ["src/objects/scene_a.o"]})

    def test_stored_data_is_refused_by_the_measure_where_no_rule_of_a_single_file_sees_it(self):
        units = {"scene_a": ["src/scene_a.c"], "scene_b": ["src/scene_b.c"]}
        before = product_drafts.unit_information(self.drafts, self.held, units)
        scene = (self.drafts / "src/scene_a.c").read_text()
        pieces = {"src/film_%02d.h" % number: WORDS[start:start + 1650]
                  for number, start in enumerate(range(0, len(WORDS), 1650))}
        forms = {"in words of letters": {"src/film.h": WORDS},
                 "split over forty files": pieces,
                 "behind 64 KiB of comment": {"src/film.h": "/* a line of comment */\n" * 4000 + WORDS},
                 "in the unit's own file": {"src/scene_a.c": scene + WORDS}}
        for name, files in forms.items():
            with self.subTest(name):
                for path, content in files.items():
                    self.write(path, content)
                self.assertEqual(self.found(unit=self.unit), {})  # no rule of a single file refuses it
                added = {path: "scene_a" for path in files if path != "src/scene_a.c"}
                refused = self.refused(unit=self.unit, measure={"units": units, "added": added, "before": before})
                self.assertEqual(refused.reasons, {"product_unit_grew": ["scene_a", product_drafts.WHOLE]})
                self.assertIn(prompts.render("shared.rejection.product_unit_grew", allowance="2,048") + ": scene_a (its files hold ",
                              str(refused))
                self.assertIn(" bytes of information, and may hold " + format(before["scene_a"] + 2048, ",") + ")", str(refused))
                for path in files:
                    (self.drafts / path).unlink()
                self.write("src/scene_a.c", scene)
        self.assertEqual(git_of(self.repo)("status", "--porcelain").decode().strip(), "")  # nothing of the candidate changed
        # Without the figures nothing is measured (the first candidate), and a reduction with them is taken.
        self.write("src/film.h", WORDS)
        self.integrate(unit=self.unit, measure=None)
        (self.drafts / "src/film.h").unlink()
        self.write("src/scene_a.c", scene[scene.index("#include"):])
        self.write("src/scene_a_parts.h", "static int parts(void) { return 1; }\n")
        self.integrate(unit=self.unit, measure={"units": units, "added": {"src/scene_a_parts.h": "scene_a"}, "before": before})
        self.assertTrue((self.repo / "src/scene_a_parts.h").is_file())

    def commit_more(self, files):
        for name, content in files.items():
            (self.repo / name).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / name).write_bytes(content if isinstance(content, bytes) else content.encode())
        git_of(self.repo)("add", "--all", "--force")
        git_of(self.repo)("-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid", "commit", "--quiet",
                          "--message", "More files of the original")
        return product_drafts.Original(git_of(self.repo), git_of(self.repo)("rev-parse", "HEAD").decode().strip())

    def test_the_original_s_own_bytes_are_never_refused_for_what_they_are_or_where_they_lie(self):
        # A kept shared library, a compiled helper nobody keeps and a vendored header, all committed by the original
        # and all in the need set: a job without a baseline of checks (every product job) takes its first candidate.
        original = self.commit_more({"assets/libnoise.so": ELF, "tools/helper.o": ELF, "vendor/stb.h": "#define STB 1\n",
                                     "src/vendor/noise.h": "#define NOISE 2\n", "vendor/unused.h": "#define UNUSED 3\n"})
        for name in ("assets/libnoise.so", "tools/helper.o", "vendor/stb.h", "src/vendor/noise.h"):
            self.write(name, (self.repo / name).read_bytes())
        take = lambda **more: rewrite.integrate(
            self.drafts, self.repo, ["assets/libnoise.so"], carried=["assets/libnoise.so"], restore=False, built=True,
            product={"original": original, "held": None, "unit": None, **more})
        take()
        held = {path.relative_to(self.repo).as_posix() for path in self.repo.rglob("*")
                if path.is_file() and ".git" not in path.relative_to(self.repo).parts[:1]}
        # The candidate holds what the drafts hold and the kept file: not the vendored file no render needs.
        self.assertEqual(held, set(product_sample.USED) | {"assets/libnoise.so", "tools/helper.o", "vendor/stb.h",
                                                           "src/vendor/noise.h"})
        # A kept file the author overwrote is left out before any rule reads it, and the candidate's is the original's.
        self.write("assets/libnoise.so", ELF + b"other")
        take()
        self.assertEqual((self.repo / "assets/libnoise.so").read_bytes(), ELF)
        # Changed or new in such a directory, and a compiled file that is not the original's: refused as in every job.
        for name, content, reason in (("vendor/stb.h", "#define STB 2\n", "unmeasured"), ("vendor/more.h", "int x;\n", "unmeasured"),
                                      ("tools/helper.o", ELF + b"other", "compiled_file"), ("tools/other.o", ELF, "compiled_file")):
            with self.subTest(name=name):
                before = (self.drafts / name).read_bytes() if (self.drafts / name).is_file() else None
                self.write(name, content)
                with self.assertRaises(rewrite.GeneratedOutputRejected) as refused:
                    take(unit=set())
                self.assertEqual(refused.exception.reasons, {reason: [name]})
                (self.drafts / name).unlink() if before is None else self.write(name, before)
        # Another job's candidate keeps such a directory whole, as it always did.
        (self.drafts / "vendor/stb.h").unlink()
        (self.drafts / "src/vendor/noise.h").unlink()
        (self.drafts / "assets/libnoise.so").unlink()
        rewrite.integrate(self.drafts, self.repo, [], restore=False)
        self.assertTrue((self.repo / "vendor/stb.h").is_file() and (self.repo / "src/vendor/noise.h").is_file())

    def test_what_a_build_left_at_the_top_is_not_judged_and_a_link_there_is_named(self):
        self.write("build/scene_a", ELF)
        self.write("build/frame.png", PNG)
        self.write("build/frames.h", TABLE)
        self.held = {**self.held, "build/old.o": "0" * 64}  # what an earlier build left and this one removed
        result = self.integrate(unit=self.unit)
        self.assertEqual(result["ignored_runtime_directories"], ["build"])
        self.assertFalse((self.repo / "build").exists())
        (self.drafts / "build/libscene.so").symlink_to("libscene.so.1")
        (self.drafts / "build/objects").mkdir()
        (self.drafts / "build/objects/latest").symlink_to("..")
        self.assertEqual(self.refused(unit=self.unit).reasons, {"symbolic_link": ["build/libscene.so", "build/objects/latest"]})
        # Another job says nothing of what lies there, as it always did.
        self.integrate(product=False, built=False)

    def test_a_mode_alone_is_another_unit_s_change_too(self):
        modes = {name: (self.drafts / name).stat().st_mode & 0o777 for name in self.held}
        (self.drafts / "src/scene_b.c").chmod(0o755)
        self.assertEqual(self.refused(unit=self.unit, held_modes=modes).reasons, {"product_other_unit": ["src/scene_b.c"]})
        (self.drafts / "src/scene_b.c").chmod(modes["src/scene_b.c"])
        (self.drafts / "src/scene_a.c").chmod(0o755)
        self.integrate(unit=self.unit, held_modes=modes)
        self.assertEqual((self.repo / "src/scene_a.c").stat().st_mode & 0o777, 0o755)

    def test_a_file_another_unit_s_call_added_is_guarded_like_the_original_s(self):
        self.write("src/scene_b_parts.h", "static int parts(void) { return 2; }\n")
        refused = self.refused(unit=self.unit, added={"src/scene_b_parts.h": "scene_b"},
                               held={**self.held, "src/scene_b_parts.h": "0" * 64})
        self.assertEqual(refused.reasons, {"product_other_unit": ["src/scene_b_parts.h"]})

    def test_a_draft_at_a_kept_path_is_left_out_and_the_candidate_keeps_the_original_s(self):
        kept = "src/common.h"
        before = (self.repo / kept).read_bytes()
        self.write(kept, "/* rewritten */\n")
        self.integrate(carried=[kept], product=True)
        self.assertEqual((self.repo / kept).read_bytes(), before)
        # Every other job refuses such a draft, in the words it always had.
        self.assertEqual(self.refused(carried=[kept], product=False, built=False).reasons, {"kept_file": [kept]})

    def test_what_a_render_reads_may_lie_among_tests_in_a_product_job_alone(self):
        self.write("tests/data/scene.json", '{"frames": 24}\n')
        self.integrate()
        self.assertTrue((self.repo / "tests/data/scene.json").is_file())
        self.assertEqual(self.refused(product=False, built=False).reasons, {"verifier_owned": ["tests/data/scene.json"]})

    def test_a_candidate_keeps_the_kept_files_and_the_notices_and_nothing_else_of_the_original(self):
        (self.repo / "LICENSE").write_text("The license\n")
        (self.repo / "pytest.ini").write_text("[pytest]\naddopts = -q\n")
        (self.repo / "fonts").mkdir()
        (self.repo / "fonts/title.ttf").write_bytes(PNG)
        self.write("fonts/title.ttf", PNG)  # the workspace's copy of the kept file
        self.write("LICENSE", "The license\n")  # the first candidate lays the notices out with the need set
        # (What a product job's seal protects is the files the job keeps: job_tools.product's seal.)
        rewrite.integrate(self.drafts, self.repo, ["fonts/title.ttf"], carried=["fonts/title.ttf"], restore=False,
                          built=True, product={"original": self.original, "held": self.held, "unit": None})
        held = {path.relative_to(self.repo).as_posix() for path in self.repo.rglob("*")
                if path.is_file() and ".git" not in path.relative_to(self.repo).parts[:1]}
        self.assertEqual(held, set(product_sample.USED) | {"LICENSE", "fonts/title.ttf"})
        self.assertEqual(product_steps.notices({"LICENSE", "docs/COPYING.txt", "src/license.c", "NOTICE.md", "render.sh",
                                                "tests/LICENSE"}), {"LICENSE", "docs/COPYING.txt", "NOTICE.md"})
        # Every other job keeps what its seal protects, as it always did.
        (self.repo / ".gitignore").write_text("out/\n")
        (self.drafts / "fonts/title.ttf").unlink()
        rewrite.integrate(self.drafts, self.repo, ["LICENSE", ".gitignore"], restore=False)
        self.assertTrue((self.repo / ".gitignore").is_file() and (self.repo / "LICENSE").is_file())

    def test_what_is_the_verifier_s_configuration_elsewhere_is_a_unit_s_file_here(self):
        # A product job runs no check: ignore rules, a test runner's settings and an ecosystem's build files are
        # taken from the drafts as their author left them.
        (self.repo / ".gitignore").write_text("out/\nbuild/\n")
        (self.repo / "package.json").write_text('{"name": "film", "scripts": {"render": "sh render.sh", "lint": "x"}}\n')
        self.write(".gitignore", "out/\n")
        self.write("package.json", '{"name": "film", "scripts": {"render": "sh render.sh"}}\n')
        self.write("setup.cfg", "[tool:pytest]\naddopts = -q\n[film]\nwidth = 64\n")
        result = self.integrate()
        for name in (".gitignore", "package.json", "setup.cfg"):
            self.assertEqual((self.repo / name).read_bytes(), (self.drafts / name).read_bytes(), name)
        self.assertEqual((result["ignored_generated_files"], result["stripped_test_runner_settings"]), ([], []))
        # Another job leaves such drafts out and keeps the original's.
        self.write(".gitignore", "other/\n")
        left = self.integrate(product=False, built=False)
        self.assertIn(".gitignore", left["ignored_generated_files"])
        self.assertEqual((self.repo / ".gitignore").read_text(), "out/\n")

    def test_a_refusal_of_another_job_has_no_product_category(self):
        # A rejection's categories are a record: one of a job that is no product job reads as it always did.
        self.write("src/frame.png", PNG)
        self.integrate(product=False, built=False)  # taken as the data it is
        (self.drafts / "link").symlink_to("src")
        self.assertEqual(self.refused(product=False, built=False).reasons, {"symbolic_link": ["link"]})
        for name in product_drafts.REASONS:
            self.assertIn(name, rewrite.REJECTIONS)


RUNNER = """from pathlib import Path
import json, sys
root, control = map(Path, sys.argv[1:3]); prompt = sys.stdin.read()
counter = control / 'count'; n = int(counter.read_text()) + 1 if counter.exists() else 1
counter.write_text(str(n)); (control / ('prompt-' + str(n))).write_text(prompt)
path = control / 'feedback.json'
feedback = json.loads(path.read_text()) if path.exists() else {}
(control / ('seen-' + str(n) + '.json')).write_text(json.dumps(feedback))
(control / ('lent-' + str(n))).write_text(str((control / 'reference').exists()))
actions = ((feedback.get('controller_request') or {}).get('instructions') or 'trim').split()
if 'trim' in actions: (root / 'core.py').write_text(TRIMMED)
if 'other' in actions: (root / 'extra.py').write_text('def export(value):\\n    return repr(value)\\n')
if 'drop' in actions: (root / 'extra.py').unlink()
if 'new' in actions: (root / 'helper.py').write_text('def helper():\\n    return 1\\n')
if 'png' in actions: (root / 'frame.png').write_bytes(PNG)
if 'table' in actions: (root / 'frames.py').write_text(TABLE)
words = WORDS.replace('/* ', '# ').replace(' */', '')
if 'store' in actions: (root / 'stored.py').write_text(words)
if 'pieces' in actions:
    for number, start in enumerate(range(0, len(words), 1600)): (root / ('piece_%02d.py' % number)).write_text(words[start:start + 1600])
if 'exec' in actions: (root / 'extra.py').chmod(0o755)
if 'left' in actions or 'link' in actions: (root / 'build').mkdir(exist_ok=True)
if 'left' in actions: (root / 'build/core.bin').write_bytes(ELF); (root / 'build/frame.png').write_bytes(PNG)
if 'link' in actions: (root / 'build/libcore.so').symlink_to('libcore.so.1')
if 'helper2' in actions: (root / 'helper.py').write_text('def helper():\\n    return 2\\n')
if 'vend' in actions: (root / 'vendor/big.py').write_text('VALUE = 2\\n')
"""
TRIMMED = "def read(config, key, default):\n    return config.get(key, default)\n"


class ProductJob(candidates.NextJob):
    """A frozen job whose configuration holds ``product``: both capabilities are selected, so the
    job has two units, ``core`` (core.py) and ``extra`` (extra.py)."""

    def selection(self, controller, percent=50):
        return {"schema_version": 3, "manifest_sha256": controller.plan["manifest_sha256"], "retain_percent": percent,
                "locked": [], "excluded": []}

    def start(self, product=True, **options):
        self.manifest["checks"].append({"name": "export-contract", "argv": [sys.executable, "-c",
                                        "from extra import export; print(export(7))"],
                                        "capabilities": ["extra"], "compare": "output"})
        with patch.object(candidates, "RUNNER", RUNNER.replace("TRIMMED", repr(TRIMMED)).replace("PNG", repr(PNG))
                          .replace("ELF", repr(ELF)).replace("WORDS", repr(WORDS))
                          .replace("TABLE", repr(TABLE.replace("static const unsigned char frame[] = {", "FRAME = [")
                                                 .replace("};", "]")))):
            super().start(**options)
        if product:
            self.config = {**self.config, "product": BLOCK}
        self.authoring = self.job_dir / "authoring"

    def original_files(self):
        return {name: (self.root / name).read_bytes() for name in ("core.py", "extra.py")}


class JobTests(ProductJob, unittest.TestCase):
    def test_the_first_candidate_is_the_original_s_own_files(self):
        self.start(max_attempts=3)
        self.assertEqual(self.drafts(), {})  # an empty workspace, as every job's is after the seal
        started = self.call("start_from_original")
        self.assertEqual((started["outcome"], started["candidate_id"], started["files"], started["kept_files"]),
                         ("done", "candidate-1", 2, 0))
        self.assertEqual(started["left_out"], 1)  # the test file: no unit owns it
        self.assertEqual({name: (self.authoring / name).read_bytes() for name in self.drafts()}, self.original_files())
        record = self.record("candidate-1")
        self.assertEqual((record["made"]["by"], record["made"]["mode"]), ("original", "product_start"))
        self.assertEqual(sorted(record["archive"]["files"]), ["core.py", "extra.py"])
        self.assertEqual(ledger.candidate(self.job_state()), "candidate-1")
        for name, content in self.original_files().items():
            self.assertEqual((self.job_dir / "worktree" / name).read_bytes(), content)
        self.assertEqual(self.progress()["author_attempts"], 0)  # no author call was made or counted
        again = self.call("start_from_original")
        self.assertEqual(again["outcome"], "blocked")
        self.assertIn("makes it once, and again only at a higher level", again["reason"])
        self.assert_original_unchanged()

    def test_the_first_candidate_holds_the_license_notices_too(self):
        (self.root / "LICENSE").write_text("The license of the fixture\n")
        (self.root / "docs").mkdir()
        (self.root / "docs" / "notes.md").write_text("Notes no render reads\n")
        self.git("add", "--all")
        self.git("commit", "--quiet", "--message", "A license and a document")
        self.start(max_attempts=3)
        started = self.call("start_from_original")
        self.assertEqual(started["outcome"], "done", started)
        self.assertEqual(sorted(self.drafts()), ["LICENSE", "core.py", "extra.py"])  # no document, no test
        self.assertEqual((self.job_dir / "worktree" / "LICENSE").read_text(), "The license of the fixture\n")
        self.assertFalse((self.job_dir / "worktree" / "docs" / "notes.md").exists())
        # No call may change it: it is a file of the original that no unit owns.
        (self.authoring / "LICENSE").write_text("Another license\n")
        found = product_drafts.problems(self.authoring, self.drafts(), product_drafts.of_job(self.config, self.job_dir / "worktree"),
                                        held=self.record(started["candidate_id"])["archive"]["files"], unit={"core.py"})
        self.assertEqual(found, {"product_other_unit": ["LICENSE"]})

    def test_the_first_candidate_is_laid_again_at_a_higher_level_of_the_need_set(self):
        # (A file of the wider level that holds more than any allowance: a first candidate is what the others are
        # measured against, and is itself measured against nothing, at whatever level it is laid.)
        (self.root / "notes.txt").write_text(WORDS.replace("/* ", "").replace(" */", ""))
        self.git("add", "--all")
        self.git("commit", "--quiet", "--message", "A long file no render reads")
        self.start(max_attempts=3)
        directory = self.job_dir / "product"
        directory.mkdir(exist_ok=True)
        # What the freeze sealed: the renders read core.py alone; a directory they listed also holds extra.py.
        (directory / "contract.json").write_text(json.dumps({"need": ["core.py"], "need_wide": ["core.py", "extra.py", "notes.txt"]}))
        narrow = self.call("start_from_original")
        self.assertEqual((narrow["outcome"], narrow["level"], narrow["files"]), ("done", "narrow", 1))
        self.assertEqual(sorted(self.drafts()), ["core.py"])
        self.assertEqual(self.record(narrow["candidate_id"])["made"]["level"], "narrow")
        self.assertEqual(product_steps.started(self.job_state()), "narrow")
        for level in ("narrow",):
            self.assertEqual(self.call("start_from_original", level=level)["outcome"], "blocked")
        wide = self.call("start_from_original", level="wide")
        self.assertEqual((wide["outcome"], wide["level"], wide["candidate_id"]), ("done", "wide", "candidate-2"))
        self.assertEqual(sorted(self.drafts()), ["core.py", "extra.py", "notes.txt"])
        whole = self.call("start_from_original", level="all")
        self.assertEqual((whole["outcome"], whole["level"]), ("done", "all"))
        self.assertEqual(sorted(self.drafts()), ["core.py", "extra.py", "notes.txt", "tests/test_core.py"])
        self.assertEqual(self.call("start_from_original", level="wide")["outcome"], "blocked")  # never down again

    def test_a_level_that_holds_no_file_more_makes_no_candidate(self):
        self.start(max_attempts=3)
        first = self.call("start_from_original")  # nothing sealed: the files the units own, at every level but all
        self.assertEqual((first["level"], sorted(self.drafts())), ("narrow", ["core.py", "extra.py"]))
        same = self.call("start_from_original", level="wide")
        self.assertEqual(same, {"outcome": "unchanged", "level": "wide", "files": 2})
        self.assertEqual(ledger.candidate(self.job_state()), first["candidate_id"])
        self.assertEqual(self.call("start_from_original", level="all")["outcome"], "done")

    def test_what_the_original_tracks_in_a_directory_no_size_counts_is_laid_and_stays_as_the_original_has_it(self):
        (self.root / "vendor").mkdir()
        (self.root / "vendor" / "big.py").write_text("VALUE = 1\n")
        (self.root / "__pycache__").mkdir()
        (self.root / "__pycache__" / "core.pyc").write_bytes(b"cache")
        self.git("add", "--all", "--force")
        self.git("commit", "--quiet", "--message", "A vendored file and a cache")
        self.start(max_attempts=4)
        # At the narrow level no render needs it: the candidate does not hold it (the need set and nothing else).
        narrow = self.call("start_from_original")
        self.assertEqual((narrow["outcome"], sorted(self.drafts())), ("done", ["core.py", "extra.py"]))
        self.assertFalse((self.job_dir / "worktree" / "vendor").exists())
        whole = self.call("start_from_original", level="all")
        self.assertEqual((whole["outcome"], whole["in_unread_directories"]), ("done", 1))  # the cache: never a draft
        self.assertEqual(whole["left_out"], 1)
        self.assertIn("vendor/big.py", self.drafts())  # the author builds with what the candidate holds
        self.assertEqual((self.job_dir / "worktree" / "vendor" / "big.py").read_text(), "VALUE = 1\n")
        # And it stays the original's: a call that changes it is refused as every job refuses a file there.
        self.call("run_agent", instructions="trim vend", capabilities=["core"])
        saved = self.call("save_candidate", reason="A change", restore_drafts=True)
        self.assertEqual((saved["outcome"], saved["codes"]), ("rejected", ["integration_rejected", "unmeasured"]))
        self.assertEqual((self.authoring / "vendor" / "big.py").read_text(), "VALUE = 1\n")

    def codes(self):
        return [code for event in json.loads((self.job_dir / "public.json").read_text())["events"]
                for code in event.get("codes") or ()]

    def test_a_start_that_is_refused_leaves_the_drafts_as_the_job_s_candidate_has_them(self):
        self.start(max_attempts=4)
        directory = self.job_dir / "product"
        directory.mkdir(exist_ok=True)
        (directory / "contract.json").write_text(json.dumps({"need": ["core.py"], "need_wide": ["core.py", "extra.py"]}))
        refusal = rewrite.GeneratedOutputRejected("Generated output was rejected.", {"non_utf8_name": ["a name"]})
        with patch.object(rewrite, "integrate", side_effect=refusal):
            refused = self.call("start_from_original")
        self.assertEqual((refused["outcome"], refused["level"]), ("rejected", "narrow"))
        self.assertEqual(self.drafts(), {})  # no candidate: no file
        self.assertNotIn("product_start", self.codes())  # and nothing says a candidate was laid
        first = self.call("start_from_original")
        self.assertEqual((first["outcome"], sorted(self.drafts())), ("done", ["core.py"]))
        self.assertEqual(self.codes().count("product_start_narrow"), 1)
        with patch.object(rewrite, "integrate", side_effect=refusal):
            refused = self.call("start_from_original", level="wide")
        self.assertEqual((refused["outcome"], refused["level"]), ("rejected", "wide"))
        self.assertEqual(ledger.candidate(self.job_state()), first["candidate_id"])
        self.assertEqual(sorted(self.drafts()), ["core.py"])  # the candidate's files again, not the wider set
        self.assertEqual(self.drafts(), self.record(first["candidate_id"])["archive"]["files"])
        self.assertNotIn("product_start_wide", self.codes())
        self.assertEqual(self.call("start_from_original", level="wide")["outcome"], "done")

    def test_only_a_product_job_has_the_tool(self):
        self.start(product=False, max_attempts=3)
        spec = job_tools.lookup("start_from_original")
        self.assertFalse(job_tools.offered(spec, self.config))
        self.assertTrue(job_tools.offered(spec, {**self.config, "product": BLOCK}))
        refused = self.call("start_from_original")
        self.assertEqual((refused["outcome"], refused["reason"]),
                         ("blocked", "Only a product job starts from the original's files"))
        self.assertEqual(self.drafts(), {})

    def test_a_call_reduces_its_own_unit_in_place_and_starts_from_the_candidate_s_files(self):
        self.start(max_attempts=3)
        self.call("start_from_original")
        called = self.call("run_agent", instructions="trim new", capabilities=["core"])
        self.assertEqual((called["outcome"], called["changes"]), ("completed", {"added": 1, "removed": 0, "modified": 1}))
        self.assertEqual(self.progress()["author_call"]["capabilities"], ["core"])  # the call's unit is on its record
        saved = self.call("save_candidate", reason="The unit core, smaller")
        self.assertEqual(saved["outcome"], "done", saved)
        self.assertEqual(sorted(self.record(saved["candidate_id"])["archive"]["files"]), ["core.py", "extra.py", "helper.py"])
        self.assertEqual((self.job_dir / "worktree" / "core.py").read_text(), TRIMMED)
        self.assertEqual((self.job_dir / "worktree" / "extra.py").read_bytes(), self.original_files()["extra.py"])

    def test_a_save_refuses_a_change_outside_the_call_s_unit(self):
        self.start(max_attempts=4)
        first = self.call("start_from_original")["candidate_id"]
        for instructions, paths in (("trim other", ["extra.py"]), ("drop", ["extra.py"])):
            with self.subTest(instructions=instructions):
                self.call("run_agent", instructions=instructions, capabilities=["core"])
                saved = self.call("save_candidate", reason="A change", restore_drafts=True)
                self.assertEqual((saved["outcome"], saved["codes"]), ("rejected", ["integration_rejected", "product_other_unit"]))
                rejection = candidates.read(self.job_dir / "attempts" / str(saved["attempt"]) / "rejection.json")
                self.assertEqual(rejection["categories"], {"product_other_unit": paths})
                self.assertIn(prompts.text("shared.rejection.product_other_unit"), rejection["message"])
                # The candidate is the one the job held, and the drafts from before the call are back.
                self.assertEqual(ledger.candidate(self.job_state()), first)
                self.assertEqual({name: (self.authoring / name).read_bytes() for name in self.drafts()}, self.original_files())
        # The next call is told why the last hand-in was refused.
        self.call("run_agent", instructions="trim", capabilities=["core"])
        self.assertEqual(self.seen(3)["rejected_output"]["categories"], {"product_other_unit": ["extra.py"]})
        self.assertEqual(self.call("save_candidate", reason="The unit core, smaller")["outcome"], "done")

    def test_a_call_that_names_the_other_unit_may_change_it(self):
        self.start(max_attempts=3)
        self.call("start_from_original")
        self.call("run_agent", instructions="other", capabilities=["extra"])
        self.assertEqual(self.call("save_candidate", reason="The unit extra")["outcome"], "done")

    def test_a_save_refuses_media_and_data_handed_in_as_text(self):
        self.start(max_attempts=4)
        self.call("start_from_original")
        for instructions, code, path in (("png", "product_binary_file", "frame.png"),
                                         ("table", "product_embedded_data", "frames.py")):
            with self.subTest(code=code):
                self.call("run_agent", instructions=instructions, capabilities=["core"])
                saved = self.call("save_candidate", reason="A change", restore_drafts=True)
                self.assertEqual((saved["outcome"], saved["codes"]), ("rejected", ["integration_rejected", code]))
                rejection = candidates.read(self.job_dir / "attempts" / str(saved["attempt"]) / "rejection.json")
                self.assertEqual(rejection["categories"], {code: [path]})

    def test_a_save_refuses_a_unit_that_holds_more_than_the_original_s_however_it_is_written(self):
        self.start(max_attempts=6)
        first = self.call("start_from_original")["candidate_id"]
        self.assertNotIn("product_added", self.record(first)["made"])
        for instructions in ("store", "trim store", "pieces"):
            with self.subTest(instructions=instructions):
                self.call("run_agent", instructions=instructions, capabilities=["core"])
                saved = self.call("save_candidate", reason="A change", restore_drafts=True)
                self.assertEqual((saved["outcome"], saved["codes"]), ("rejected", ["integration_rejected", "product_unit_grew"]))
                rejection = candidates.read(self.job_dir / "attempts" / str(saved["attempt"]) / "rejection.json")
                self.assertEqual(rejection["categories"], {"product_unit_grew": ["core", product_drafts.WHOLE]})
                self.assertIn(prompts.render("shared.rejection.product_unit_grew", allowance="2,048") + ": core (its files hold ",
                              rejection["message"])
                self.assertEqual(ledger.candidate(self.job_state()), first)
        # A reduction with a small new file is taken, and the record says whose the new file is.
        self.call("run_agent", instructions="trim new", capabilities=["core"])
        saved = self.call("save_candidate", reason="The unit core, smaller")
        self.assertEqual(saved["outcome"], "done", saved)
        self.assertEqual(self.record(saved["candidate_id"])["made"]["product_added"], {"helper.py": "core"})

    def test_a_file_a_call_added_is_its_unit_s_from_then_on(self):
        self.start(max_attempts=8)
        self.call("start_from_original")
        self.call("run_agent", instructions="trim new", capabilities=["core"])
        second = self.call("save_candidate", reason="The unit core, smaller")["candidate_id"]
        # A call for the other unit may not change it, and what it adds to it would count for the unit core.
        self.call("run_agent", instructions="helper2", capabilities=["extra"])
        saved = self.call("save_candidate", reason="A change", restore_drafts=True)
        self.assertEqual((saved["outcome"], saved["codes"]), ("rejected", ["integration_rejected", "product_other_unit"]))
        rejection = candidates.read(self.job_dir / "attempts" / str(saved["attempt"]) / "rejection.json")
        self.assertEqual(rejection["categories"], {"product_other_unit": ["helper.py"]})
        self.call("run_agent", instructions="helper2", capabilities=["core"])
        third = self.call("save_candidate", reason="The unit core again")
        self.assertEqual(third["outcome"], "done", third)
        self.assertEqual(self.record(third["candidate_id"])["made"]["product_added"], {"helper.py": "core"})
        # Put back to the first candidate's, the unit core has no such file, and the record names none.
        reverted = self.call("revert_product_changes", reason="Back", unit="core", files=["core.py", "helper.py"],
                             candidate_id="candidate-1")
        self.assertEqual(reverted["outcome"], "done", reverted)
        self.assertNotIn("product_added", self.record(reverted["candidate_id"])["made"])
        # A candidate restored holds the file again, with its unit: the newest record that names the path says it.
        restored = self.call("restore_candidate", candidate_id=second, reason="The smaller core again")
        self.assertEqual(restored["outcome"], "done", restored)
        self.assertEqual(self.record(restored["candidate_id"])["made"]["product_added"], {"helper.py": "core"})

    def test_a_mode_alone_is_a_change_that_a_save_holds_to_the_unit(self):
        self.start(max_attempts=5)
        self.call("start_from_original")
        self.call("run_agent", instructions="trim exec", capabilities=["core"])
        saved = self.call("save_candidate", reason="A change", restore_drafts=True)
        self.assertEqual((saved["outcome"], saved["codes"]), ("rejected", ["integration_rejected", "product_other_unit"]))
        rejection = candidates.read(self.job_dir / "attempts" / str(saved["attempt"]) / "rejection.json")
        self.assertEqual(rejection["categories"], {"product_other_unit": ["extra.py"]})
        self.call("run_agent", instructions="exec", capabilities=["extra"])
        saved = self.call("save_candidate", reason="The unit extra, executable")
        self.assertEqual(saved["outcome"], "done", saved)
        self.assertEqual(self.record(saved["candidate_id"])["archive"]["modes"]["extra.py"], 0o755)

    def test_what_a_build_left_at_the_top_is_not_judged_and_a_link_there_is_named(self):
        self.start(max_attempts=5)
        self.call("start_from_original")
        self.call("run_agent", instructions="trim left", capabilities=["core"])
        saved = self.call("save_candidate", reason="The unit core, smaller")
        self.assertEqual(saved["outcome"], "done", saved)
        self.assertFalse((self.job_dir / "worktree" / "build").exists())
        self.call("run_agent", instructions="link", capabilities=["core"])
        saved = self.call("save_candidate", reason="A change", restore_drafts=True)
        self.assertEqual(saved["outcome"], "rejected", saved)
        rejection = candidates.read(self.job_dir / "attempts" / str(saved["attempt"]) / "rejection.json")
        self.assertEqual(rejection["categories"], {"symbolic_link": ["build/libcore.so"]})

    def test_a_merge_takes_no_draft_that_a_save_refused(self):
        self.start(max_attempts=5)
        first = self.call("start_from_original")["candidate_id"]
        self.call("run_agent", instructions="trim", capabilities=["core"])
        second = self.call("save_candidate", reason="The unit core, smaller")["candidate_id"]
        # A call for core that also changed the other unit's file: refused, and its drafts stay where they are.
        self.call("run_agent", instructions="other new", capabilities=["core"])
        refused = self.call("save_candidate", reason="A change")
        self.assertEqual((refused["outcome"], refused["codes"]), ("rejected", ["integration_rejected", "product_other_unit"]))
        self.assertNotEqual((self.authoring / "extra.py").read_bytes(), self.original_files()["extra.py"])
        # A merge names no unit: it takes its parts, and every other draft is the current candidate's again.
        merged = self.call("merge_candidate_parts", reason="The original's core again", discard_drafts=True,
                           parts=[{"candidate_id": first, "paths": ["core.py"]}])
        self.assertEqual(merged["outcome"], "done", merged)
        archive = self.job_dir / "candidates" / merged["candidate_id"]
        self.assertEqual(sorted(self.record(merged["candidate_id"])["archive"]["files"]), ["core.py", "extra.py"])
        self.assertEqual({name: (archive / name).read_bytes() for name in ("core.py", "extra.py")}, self.original_files())
        self.assertEqual((self.job_dir / "worktree" / "extra.py").read_bytes(), self.original_files()["extra.py"])
        self.assertFalse((self.authoring / "helper.py").exists())
        # Another job's merge leaves the drafts it did not copy, as it always did.
        self.assertEqual(second, "candidate-2")

    def test_another_job_takes_the_same_drafts_as_it_always_did(self):
        # Nothing changes for a job without the key: no unit on a call's record, no refusal of these files.
        self.start(product=False, max_attempts=3)
        self.call("run_agent", instructions="trim other png table", capabilities=["core"])
        self.assertNotIn("capabilities", self.progress()["author_call"])
        self.assertEqual(authoring.product_call(self.config, {"scope": "scope-1", "capabilities": ["core"]}), {})
        saved = self.call("save_candidate", reason="An implementation")
        self.assertEqual(saved["outcome"], "done", saved)
        self.assertEqual(sorted(self.record(saved["candidate_id"])["archive"]["files"]),
                         ["core.py", "extra.py", "frame.png", "frames.py"])

    def test_a_kept_file_of_the_drafts_is_brought_back_to_the_original_s(self):
        self.start(max_attempts=3)
        self.call("start_from_original")
        (self.authoring / "extra.py").write_text("changed\n")
        (self.authoring / "core.py").unlink()

        class Context:
            worktree = self.job_dir / "worktree"
        healed = product_steps.heal_kept(Context, self.authoring, {"core.py", "extra.py", "absent.bin"})
        self.assertEqual(healed, ["core.py", "extra.py"])
        self.assertEqual({name: (self.authoring / name).read_bytes() for name in self.drafts()}, self.original_files())
        self.assertEqual(product_steps.heal_kept(Context, self.authoring, {"core.py", "extra.py"}), [])

    def test_a_save_puts_the_original_s_back_where_a_call_changed_a_kept_file(self):
        self.start(max_attempts=3)
        self.call("start_from_original")
        with patch.object(product_steps, "kept_files", return_value={"extra.py"}):
            self.call("run_agent", instructions="trim other", capabilities=["core"])
            self.assertNotEqual((self.authoring / "extra.py").read_bytes(), self.original_files()["extra.py"])
            saved = self.call("save_candidate", reason="The unit core, smaller")
        # No refusal: the candidate holds the original's whatever the draft was, and the drafts hold it again.
        self.assertEqual(saved["outcome"], "done", saved)
        self.assertEqual((self.authoring / "extra.py").read_bytes(), self.original_files()["extra.py"])
        archive = self.job_dir / "candidates" / saved["candidate_id"]
        self.assertEqual((archive / "extra.py").read_bytes(), self.original_files()["extra.py"])
        self.assertEqual((archive / "core.py").read_text(), TRIMMED)

    def reduced(self):
        """Three candidates: the original's files, then the unit core smaller with a new file, then the unit
        extra changed; returns their ids."""
        first = self.call("start_from_original")["candidate_id"]
        self.call("run_agent", instructions="trim new", capabilities=["core"])
        second = self.call("save_candidate", reason="The unit core, smaller")["candidate_id"]
        self.call("run_agent", instructions="other", capabilities=["extra"])
        third = self.call("save_candidate", reason="The unit extra, changed")["candidate_id"]
        return first, second, third

    def held(self, candidate_id):
        archive = self.job_dir / "candidates" / candidate_id
        return {name: (archive / name).read_bytes() for name in self.record(candidate_id)["archive"]["files"]}

    def test_files_are_put_back_to_an_earlier_candidate_s_and_the_rest_stays(self):
        self.start(max_attempts=4)
        first, second, third = self.reduced()
        reverted = self.call("revert_product_changes", reason="The unit core changed the product",
                             files=["core.py", "helper.py", "extra.py.absent"], candidate_id=first)
        self.assertEqual((reverted["outcome"], reverted["files"], reverted["reverted_to"]),
                         ("done", ["core.py", "helper.py"], first))
        fourth = reverted["candidate_id"]
        # The unit core is the original's again (the file its call added is gone), the unit extra keeps its change.
        self.assertEqual(self.held(fourth), {"core.py": self.original_files()["core.py"],
                                             "extra.py": self.held(third)["extra.py"]})
        made = self.record(fourth)["made"]
        self.assertEqual((made["by"], made["mode"], made["reverted_to"], made["reverted_from"], made["files"]),
                         ("revert", "product_revert", first, third, 2))
        self.assertEqual({name: (self.authoring / name).read_bytes() for name in self.drafts()}, self.held(fourth))
        self.assertEqual({name: (self.job_dir / "worktree" / name).read_bytes() for name in self.held(fourth)},
                         self.held(fourth))
        self.assertEqual(self.progress()["author_attempts"], 2)  # no author call was made or counted
        # By unit: the unit's own files, as far as they differ.
        by_unit = self.call("revert_product_changes", reason="The unit extra too", unit="extra", candidate_id=first)
        self.assertEqual((by_unit["outcome"], by_unit["files"], by_unit["unit"]), ("done", ["extra.py"], "extra"))
        self.assertEqual(self.held(by_unit["candidate_id"]), self.original_files())
        # Nothing differs any more: nothing is saved.
        again = self.call("revert_product_changes", reason="Once more", unit="extra", candidate_id=first)
        self.assertEqual((again["outcome"], again["files"]), ("unchanged", []))
        self.assertEqual(ledger.candidate(self.job_state()), by_unit["candidate_id"])
        # Files can also be brought to a LATER candidate's: one unit's change, taken again.
        taken = self.call("revert_product_changes", reason="The unit core's change again",
                          files=["core.py", "helper.py"], candidate_id=second)
        self.assertEqual(self.held(taken["candidate_id"]), {**self.original_files(), **self.held(second)})

    def test_a_revert_names_its_files_and_its_candidate(self):
        self.start(max_attempts=4)
        first, _, third = self.reduced()
        for params, words in (({}, "files, or a unit"),
                              ({"unit": "nope", "candidate_id": first}, "names no unit"),
                              ({"files": ["core.py"], "candidate_id": "candidate-99"}, "Unknown candidate"),
                              # No comparison of the product is on record yet: the candidate has to be named.
                              ({"files": ["core.py"]}, "name candidate_id")):
            refused = self.call("revert_product_changes", reason="Back", **params)
            self.assertEqual(refused["outcome"], "blocked", params)
            self.assertIn(words, refused["reason"])
        self.assertEqual(ledger.candidate(self.job_state()), third)
        # Without a name it is the last candidate whose product a comparison found identical.
        with patch.object(product_steps, "last_good", return_value=first):
            reverted = self.call("revert_product_changes", reason="Back to the last good one", unit="core")
        self.assertEqual((reverted["outcome"], reverted["reverted_to"], reverted["files"]), ("done", first, ["core.py"]))
        # Files with a unit: the unit says whose change they are, and the files are what is put back.
        labelled = self.call("revert_product_changes", reason="The file its call added", files=["helper.py"],
                             unit="core", candidate_id=first)
        self.assertEqual((labelled["outcome"], labelled["files"], labelled["unit"]), ("done", ["helper.py"], "core"))

    def test_the_last_good_candidate_is_the_newest_one_a_comparison_found_identical(self):
        def line(seq, candidate, outcome, tier="probe", status="ok", kind="product"):
            return {"seq": seq, "tool": "compare_product", "status": status, "candidate": candidate,
                    "artifacts": [{"id": kind + "-" + str(seq), "kind": kind, "sha256": ""}],
                    "content": {"kind": "product", "tier": tier, "outcome": outcome}}
        history = (line(1, "candidate-1", "identical"), line(2, "candidate-2", "different"),
                   line(3, "candidate-3", "within_tolerance"), line(4, "candidate-4", "identical", status="error"),
                   line(5, "candidate-5", "not_built"), line(6, "candidate-6", "identical", kind="verification"),
                   line(7, "candidate-1", "identical", tier="full"))
        state = job_tools.JobState({"job_dir": "/nonexistent"}, None, {}, history, history)
        contents = {entry["artifacts"][0]["id"]: entry["content"] for entry in history}
        with patch.object(ledger, "_content", side_effect=lambda job_dir, reference: contents[reference["id"]]):
            self.assertEqual(product_steps.last_good(state), "candidate-1")  # the full comparison is the newest
            self.assertEqual(product_steps.last_good(state, "probe"), "candidate-3")
            self.assertEqual(product_steps.last_good(state, "full"), "candidate-1")
            self.assertIsNone(product_steps.last_good(job_tools.JobState({"job_dir": "/x"}, None, {}, history[1:2], history[1:2])))
            # A pass within the bounds of a visual comparison renders the product as well: such a candidate is a good
            # one, the one a revert goes back to and the one a delivery may take. What compared nothing is none.
            self.assertEqual(set(product_steps.GOOD), {"identical", "within_tolerance", "within_bounds"})
            looked = (line(1, "candidate-1", "identical"), line(2, "candidate-2", "within_bounds", tier="full"),
                      line(3, "candidate-3", "within_bounds"), line(4, "candidate-4", "different"),
                      line(5, "candidate-5", "not_compared", tier="full"), line(6, "candidate-6", "bounds"))
            contents.update({entry["artifacts"][0]["id"]: entry["content"] for entry in looked})
            state = job_tools.JobState({"job_dir": "/nonexistent"}, None, {}, looked, looked)
            self.assertEqual(product_steps.last_good(state), "candidate-3")
            self.assertEqual(product_steps.last_good(state, "probe"), "candidate-3")
            self.assertEqual(product_steps.last_good(state, "full"), "candidate-2")

    def test_only_a_product_job_puts_files_back(self):
        self.start(product=False, max_attempts=3)
        self.assertFalse(job_tools.offered(job_tools.lookup("revert_product_changes"), self.config))
        self.call("run_agent", instructions="trim")
        first = self.call("save_candidate", reason="An implementation")["candidate_id"]
        refused = self.call("revert_product_changes", reason="Back", files=["core.py"], candidate_id=first)
        self.assertEqual((refused["outcome"], refused["reason"]),
                         ("blocked", "Only a product job puts files back to an earlier candidate's"))

    def test_a_product_job_builds_from_source_and_works_with_the_ledger_as_a_controller_job_does(self):
        plan = {"selection": {"kept": []}, "capabilities": [], "manifest": {"capabilities": [], "checks": []}}
        self.assertTrue(authoring.built_from_source({"product": BLOCK}, plan))
        self.assertFalse(authoring.built_from_source({}, plan))
        product, controller, fixed = ({"strategy": {"name": name}} for name in ("product", "controller", "fixed"))
        self.assertEqual((ledger.enabled(product), ledger.enabled(controller), ledger.enabled(fixed), ledger.enabled({})),
                         (True, True, False, False))
        self.assertEqual(job_tools.layering(product), job_tools.layering(controller))
        self.assertEqual((job_tools.layering(product)["max_agents"], job_tools.layering(fixed), job_tools.layering({})),
                         (4, None, None))
        wide = {"strategy": {"name": "product", "parallel": {"enabled": True, "max_agents": 8, "speculation": 2, "widen": True}}}
        self.assertEqual(job_tools.layering(wide)["max_agents"], 8)
        self.assertEqual((job_tools.pipeline(product), job_tools.layout(product)), (False, "separate"))


class RenderGivenTests(render_tests.Rendering):
    """What one render is given beside the block's own (product_runs.render's ``more``): variables for every
    build step and every command of it, and a directory outside the tree that they may write."""

    def test_the_build_steps_and_the_commands_of_one_render_get_the_variables_and_may_write_the_directory(self):
        from nanolize import product_runs
        given = Path(tempfile.mkdtemp(dir=self.top))
        product = render_tests.block(
            {"id": "made", "argv": ["sh", "-c", 'echo "$GIVEN" > "$GIVEN_DIR/command.txt" && ./render.sh'],
             "outputs": [render_tests.FILM], "timeout": 120},
            build=[{"argv": ["sh", "-c", 'echo "$GIVEN" > "$GIVEN_DIR/build.txt"'], "timeout": 60}])
        more = {"env": {"GIVEN": "a word", "GIVEN_DIR": str(given)}, "writable": [given]}
        tree, answer = self.render(product, more=more)
        self.assertEqual((answer["build"]["status"], answer["commands"]["made"]["status"]), ("built", "rendered"), answer)
        self.assertEqual(((given / "build.txt").read_text(), (given / "command.txt").read_text()), ("a word\n", "a word\n"))
        # The block's own environment is still the steps': only what is named is put over it.
        made = product_runs._given({"name": "step", "env": {"FFMPEG": "ffmpeg", "GIVEN": "the block's"}, "_writable": ["/kept"]}, more)
        self.assertEqual((made["env"], made["_writable"]), ({"FFMPEG": "ffmpeg", "GIVEN": "a word", "GIVEN_DIR": str(given)},
                                                             ["/kept", str(given)]))
        self.assertEqual(product_runs._given({"name": "step"}, None), {"name": "step"})
        # A render that is given nothing has no such variable: the same block's build step writes nowhere it may.
        for name in ("build.txt", "command.txt"):
            (given / name).unlink()
        tree, answer = self.render(product)
        self.assertNotEqual(answer["commands"]["made"]["status"], "rendered")
        self.assertEqual(list(given.iterdir()), [])


    def test_each_step_of_a_counted_render_is_wrapped_on_the_environment_it_runs_with(self):
        # A block that names its compiler by a PATH of its own is built by that compiler, counted or not: the
        # wrappers of a step stand before the PATH and the PYTHONPATH that step runs with, never this process's.
        from nanolize import product_runs, runtime_guard
        counted = Path(tempfile.mkdtemp(dir=self.top)) / "coverage"
        tools = {}
        for word in ("first", "second"):
            tools[word] = Path(tempfile.mkdtemp(dir=self.top))
            (tools[word] / "cc").write_text('#!/bin/sh\nif [ "$1" = --version ]; then echo "Free Software Foundation"; '
                                            'else echo "%s"; fi\n' % word)
            (tools[word] / "cc").chmod(0o755)
        paths = {word: "%s:/usr/bin:/bin" % tools[word] for word in tools}
        own = str(Path(product_runs.__file__).resolve().parent.parent)  # nanolize's own root: no check's
        checks = [{"name": "plain"},  # names no variable: what a check inherits
                  {"name": "block", "env": {"PATH": paths["second"], "PYTHONPATH": "/the/block/names", "FFMPEG": "ffmpeg"},
                   "_writable": ["/kept"]},
                  {"name": "again", "env": {"OTHER": "1"}}]
        with runtime_guard.inheriting_environment({"PATH": paths["first"], "PYTHONPATH": own + os.pathsep + "/the/batch/has"}), \
                patch.dict(os.environ, {"PATH": "/not/this:/usr/bin:/bin", "PYTHONPATH": "/nor/this"}):
            more = product_runs._counting({"coverage": counted, "writable": [counted]}, checks)
        plain, block, again = (product_runs._given(made, more) for made in checks)
        self.assertEqual(plain["env"], {"PATH": "%s/bin:%s" % (counted, paths["first"]),
                                        "PYTHONPATH": "%s/python:/the/batch/has" % counted, "NANOLIZE_COVERAGE": str(counted),
                                        "NODE_V8_COVERAGE": "%s/data/node" % counted})
        self.assertEqual(block["env"], {"PATH": "%s/bin-1:%s" % (counted, paths["second"]), "FFMPEG": "ffmpeg",
                                        "PYTHONPATH": "%s/python:/the/block/names" % counted, "NANOLIZE_COVERAGE": str(counted),
                                        "NODE_V8_COVERAGE": "%s/data/node" % counted})
        self.assertEqual((again["env"]["PATH"], again["env"]["OTHER"]), (plain["env"]["PATH"], "1"))  # the same PATH: the same wrappers
        said = [subprocess.run([str(counted / name / "cc"), "a.c"], capture_output=True, text=True).stdout for name in ("bin", "bin-1")]
        self.assertEqual(said, ["first\n", "second\n"])
        self.assertEqual((plain["_writable"], block["_writable"]), ([str(counted)], ["/kept", str(counted)]))
        # A step is made when the steps before it have run, and those may write the directory: a link one of
        # them left there is never written through. Making a step writes nothing at all.
        outside = self.top / "the-account-s-own.txt"
        outside.write_text("kept")
        for name in ("bin/cc", "bin-1/cc", "python/sitecustomize.py"):
            (counted / name).unlink()
            (counted / name).symlink_to(outside)
        self.assertEqual([product_runs._given(made, more)["env"] for made in checks], [plain["env"], block["env"], again["env"]])
        self.assertEqual((outside.read_text(), (counted / "bin" / "cc").is_symlink()), ("kept", True))

    def test_a_counted_render_of_a_batch_is_prepared_before_it_runs_and_reads_its_counts_in_the_batch_s_time(self):
        import time
        from nanolize import product_coverage, product_runs, product_video
        seen, tools = {}, {}
        for word in ("first", "second", "none"):  # two toolchains with a gcov of their own, and one without
            tools[word] = Path(tempfile.mkdtemp(dir=self.top))
            if word != "none":
                (tools[word] / "gcov").write_text("#!/bin/sh\n")
                (tools[word] / "gcov").chmod(0o755)
        path = lambda word: {"PATH": "%s:/usr/local/nowhere" % tools[word]}

        def counted(command, build=None, compilers=None):
            """One counted render of a batch whose command runs with the PATH ``command`` names and whose build
            step with ``build``'s (the block's where None); the render and the reading replaced."""
            product = render_tests.block(build=[{"argv": ["true"], "timeout": 60, **({"env": path(build)} if build else {})}])
            product["env"] = {**product["env"], **path(command)}

            def render(tree, block, names, **given):
                seen["more"] = dict(given["more"])
                seen["prepared"] = sorted(item.name for item in Path(given["more"]["coverage"]).iterdir())
                return {"build": None, "commands": {names[0]: {"status": "rendered"}}, "seconds": 0.0}

            def collect(tree, directory, files, **given):
                seen["collect"] = (Path(directory), list(files), given)
                raise TimeoutError("The time of the batch ended while the counts of the render were read")

            entry = {"name": "coverage", "commands": ["film"], "commit": self.head, "coverage": ["src/common.h"],
                     **({"compilers": compilers} if compilers else {})}
            with patch.object(product_runs, "render", render), patch.object(product_coverage, "collect", collect):
                return product_runs._alone(self.root, product, entry, product_video.tools(), None, deadline, [])

        deadline = time.monotonic() + 300
        answer = counted("first")
        # The batch names the directory of the counts and no variable of its own; what each step is given was
        # made on that step's environment, for the build step and the command, before the render was called.
        self.assertEqual(sorted(seen["more"]), ["_envs", "_over", "_paths", "_plain", "coverage", "wrapped", "writable"])
        # (The wrappers of compilers that are called by a full path would lie beside the counts, not in what the render writes.)
        self.assertEqual((seen["more"]["wrapped"].parent, seen["more"]["wrapped"].name),
                         (seen["more"]["coverage"].parent, "wrapped"))
        # (The entry names no compiler that the build calls by a full path: none is wrapped where it stands, and
        # none of them is without a wrapper.)
        self.assertEqual((seen["more"]["_over"], seen["more"]["_plain"]), ([], False))
        self.assertEqual(seen["more"]["writable"], [seen["more"]["coverage"]])
        self.assertEqual(sorted(seen["more"]["_envs"]), ["product-build-1", "product-command-film"])
        self.assertEqual(seen["prepared"], ["bin", "data", "python"])
        # The counts are read in the batch's time, by the gcov on the PATH the steps ran with: the compiler's own.
        # Clang's are read by the llvm-cov found the same way: that PATH names none, and none beside a clang.
        self.assertEqual(seen["collect"], (seen["more"]["coverage"], ["src/common.h"],
                                           {"gcov": str(tools["first"] / "gcov"), "deadline": deadline,
                                            "llvm_cov": str(seen["more"]["coverage"] / "no-llvm-cov"),
                                            "wrapped": [], "unwrapped": False}))
        # Counts that were not read in the batch's time are no hint, and the render is still the render.
        self.assertEqual(answer["coverage_error"], "TimeoutError: The time of the batch ended while the counts of the render were read")
        self.assertEqual((answer["commands"]["film"]["status"], "coverage" in answer), ("rendered", False))
        # Steps whose PATHs name different ones, or none: no program reads the compiled code's counts (one that
        # does not exist is named), never this process's own gcov, which may be another release's.
        for command, build in (("first", "second"), ("none", None), ("first", "none")):
            counted(command, build)
            reader = Path(seen["collect"][2]["gcov"])
            self.assertEqual((reader.parent, reader.exists()), (seen["more"]["coverage"], False), (command, build))
        self.assertEqual(seen["prepared"], ["bin", "bin-1", "data", "python"])  # two PATHs, two sets of wrappers
        # The reader of clang's counts stands on the PATH, or beside the clang that PATH names (through its links).
        (tools["none"] / "llvm-cov").write_text("#!/bin/sh\n")
        (tools["none"] / "llvm-cov").chmod(0o755)
        counted("none")
        self.assertEqual(seen["collect"][2]["llvm_cov"], str(tools["none"] / "llvm-cov"))
        release = Path(tempfile.mkdtemp(dir=self.top))
        for name in ("clang", "llvm-cov"):
            (release / name).write_text("#!/bin/sh\n")
            (release / name).chmod(0o755)
        (tools["first"] / "clang++").symlink_to(release / "clang")
        counted("first")
        self.assertEqual(seen["collect"][2]["llvm_cov"], str(release.resolve() / "llvm-cov"))
        counted("first", "none")  # two steps, two places: no reader
        self.assertFalse(Path(seen["collect"][2]["llvm_cov"]).exists())
        # A compiler of the recorded render that no wrapper can stand for (one of the tree itself): the reading is
        # told, and says nothing of compiled code then.
        counted("first", compilers=["@ROOT@/tools/gcc"])
        self.assertEqual((seen["collect"][2]["wrapped"], seen["collect"][2]["unwrapped"]), ([], True))


def types_context(job):
    """What product_steps.told reads of a tool's context, for a job of the film fixture."""
    import types
    return types.SimpleNamespace(config=job.config, job_dir=job.directory, state=film.read_state(job.config))


def self_plan(job):
    return json.loads((job.directory / "plan.json").read_text())


class GroupTests(film.FilmJob):
    """A layer of units reduced at once (run_parallel_agents, split) in a real product job of the sample film."""

    def group(self, *units):
        return self.call("run_parallel_agents", group="split", reason="One layer of units", requests=[
            {"role": "implement", "capabilities": [unit]} for unit in units])

    def test_what_each_unit_s_author_changed_added_and_removed_is_merged(self):
        first = self.frozen({"unit-scene-a": {"implement": ["header_a parts_a"]}, "unit-scene-b": {"implement": ["drop_b"]}})
        merged = self.group("unit-scene-a", "unit-scene-b")
        self.assertEqual((merged["outcome"], merged["base"]), ("done", first), merged)
        self.assertEqual(merged["removed"], ["src/scene_b.c"])  # the file the second author removed is gone from the merge
        self.assertEqual([item["path"] for item in merged["deleted"]], ["src/scene_b.c"])
        held, before = self.files(merged["candidate_id"]), self.files(first)
        self.assertEqual(sorted(held), sorted({*before, "src/scene_a_parts.h"} - {"src/scene_b.c"}))
        self.assertNotIn("Scene A, two travelling waves", held["src/scene_a.c"])
        self.assertFalse((self.directory / "worktree" / "src" / "scene_b.c").exists())
        # Each request's own candidate holds the first candidate's files and that request's change alone.
        one, two = (entry["candidate_id"] for entry in merged["requests"])
        self.assertEqual(sorted(self.files(one)), sorted({*before, "src/scene_a_parts.h"}))
        self.assertEqual(sorted(self.files(two)), sorted(set(before) - {"src/scene_b.c"}))

    def test_a_request_that_changed_another_unit_s_file_is_not_merged_and_the_others_are(self):
        first = self.frozen({"unit-scene-a": {"implement": ["header_a touch_b"]}, "unit-scene-b": {"implement": ["header_b"]},
                             "unit-shared": {"implement": ["png"]}})
        merged = self.group("unit-scene-a", "unit-scene-b", "unit-shared")
        self.assertEqual(merged["outcome"], "partial", merged)
        one, two, three = merged["requests"]
        self.assertIsNone(one["candidate_id"])
        self.assertIn(prompts.text("shared.rejection.product_other_unit") + ": src/scene_b.c", one["not_saved"])
        self.assertIn(prompts.text("shared.rejection.product_binary_file") + ": src/frame.png", three["not_saved"])
        self.assertEqual((two["candidate_id"] is not None, "not_saved" in two), (True, False))
        held, before = self.files(merged["candidate_id"]), self.files(first)
        self.assertEqual({name for name in held if held[name] != before.get(name)}, {"src/scene_b.c"})
        self.assertTrue(held["src/scene_b.c"].startswith("#include"))

    def test_a_request_whose_unit_grew_or_that_touched_a_mode_is_not_merged_and_the_file_it_adds_is_its_unit_s(self):
        first = self.frozen({"unit-scene-a": {"implement": ["store", "header_a parts_a"]},
                             "unit-scene-b": {"implement": ["header_b", "parts_change"]},
                             "unit-shared": {"implement": ["exec_b", "ease"]}}, max_attempts=12)
        merged = self.group("unit-scene-a", "unit-scene-b", "unit-shared")
        self.assertEqual(merged["outcome"], "partial", merged)
        one, two, three = merged["requests"]
        self.assertIsNone(one["candidate_id"])
        self.assertIn(prompts.render("shared.rejection.product_unit_grew", allowance="2,048") + ": the whole candidate (its files hold ",
                      one["not_saved"])
        self.assertIn(", unit-scene-a (its files hold ", one["not_saved"])
        self.assertIn(prompts.text("shared.rejection.product_other_unit") + ": src/scene_b.c", three["not_saved"])
        held, before = self.files(merged["candidate_id"]), self.files(first)
        self.assertEqual({name for name in held if held[name] != before.get(name)}, {"src/scene_b.c"})
        # The second group: scene a's call adds a file, which the records count for its unit from then on.
        again = self.group("unit-scene-a", "unit-shared")
        self.assertEqual(again["outcome"], "done", again)
        state = film.read_state(self.config)
        records = {item["id"]: item for item in ledger.candidates(state)}
        self.assertEqual(records[again["candidate_id"]]["made"]["product_added"], {"src/scene_a_parts.h": "unit-scene-a"})
        self.assertEqual(records[again["requests"][0]["candidate_id"]]["made"]["product_added"],
                         {"src/scene_a_parts.h": "unit-scene-a"})
        self.assertNotIn("product_added", records[again["requests"][1]["candidate_id"]]["made"])
        # The third: scene b's call changes that file, and its request is not saved.
        third = self.group("unit-scene-b", "unit-driver")
        self.assertIn(prompts.text("shared.rejection.product_other_unit") + ": src/scene_a_parts.h",
                      third["requests"][0]["not_saved"])
        self.assertEqual(ledger.candidate(film.read_state(self.config)), again["candidate_id"])

    def test_a_workspace_s_drafts_saved_by_hand_are_held_to_the_unit_of_their_call(self):
        first = self.frozen({"unit-scene-a": {"implement": ["header_a touch_b", "header_a parts_a"]},
                             "unit-scene-b": {"implement": ["header_b"]}})
        workspace = self.call("create_implementation_workspace", reason="Another try", candidate_id=first)["workspace_id"]
        ran = self.call("run_workspace_agents", requests=[{"workspace_id": workspace, "capabilities": ["unit-scene-a"]}])
        self.assertEqual(ran["calls"][0]["outcome"], "completed", ran)
        # The save names no request: the job's journal says the call was for the unit scene a.
        refused = self.call("save_workspace_candidate", workspace_id=workspace, reason="Its drafts")
        self.assertEqual(refused["outcome"], "blocked", refused)
        self.assertIn(prompts.text("shared.rejection.product_other_unit") + ": src/scene_b.c", refused["reason"])
        # The newest call of a workspace says whose its drafts are: after one for scene b, scene a's file is not its.
        self.call("run_workspace_agents", requests=[{"workspace_id": workspace, "capabilities": ["unit-scene-b"]}])
        refused = self.call("save_workspace_candidate", workspace_id=workspace, reason="Its drafts")
        self.assertIn(prompts.text("shared.rejection.product_other_unit") + ": src/scene_a.c", refused["reason"])
        state = film.read_state(self.config)
        self.assertEqual(product_steps.workspace_request(state, workspace)["capabilities"], ["unit-scene-b"])
        self.assertIsNone(product_steps.workspace_request(state, "workspace-000000000000"))
        # A workspace whose call kept to its unit is saved, and its record says whose the file it added is.
        other = self.call("create_implementation_workspace", reason="A third try", candidate_id=first)["workspace_id"]
        self.call("run_workspace_agents", requests=[{"workspace_id": other, "capabilities": ["unit-scene-a"]}])
        saved = self.call("save_workspace_candidate", workspace_id=other, reason="Its drafts")
        self.assertEqual(saved["outcome"], "saved", saved)
        record = next(item for item in ledger.candidates(film.read_state(self.config)) if item["id"] == saved["candidate_id"])
        self.assertEqual(record["made"]["product_added"], {"src/scene_a_parts.h": "unit-scene-a"})

    def codes(self):
        return [code for event in json.loads((self.directory / "public.json").read_text())["events"] for code in event.get("codes") or ()]

    def test_no_word_of_a_recorded_command_that_an_author_is_told_names_a_place_of_the_job_s_own(self):
        first = self.frozen({})
        places = [str(self.directory), str(self.state), str(self.root)]
        # The render the freeze recorded: its commands are told as the trace wrote them, relative to the tree.
        self.call("run_agent", role="implement", capabilities=["unit-scene-a"])
        replay = self.seen("unit-scene-a", "implement", 1)["product"]["replay"]
        words = [word for step in replay for command in step["commands"] for word in command]
        self.assertIn("./build/scene_a", words)
        self.assertFalse([word for word in words if word.startswith("/") or any(place in word for place in places)], words)
        self.assertEqual(self.call("save_candidate", reason="Nothing changed")["outcome"], "done")
        # A recording whose command names the job's own places (an output written there, the original's checkout,
        # the kept reference): each such word is not told, alone or after an equals sign; every other word is.
        graph_file = self.directory / "product" / "graph.json"
        graph = json.loads(graph_file.read_text())
        step = next(step for step in graph["steps"] if step["id"] == replay[0]["step"])
        step["commands"] = [["./build/scene_a", "32", str(self.root / "assets"), "--log=" + str(self.directory / "render.log"),
                             "/usr/bin/env", str(self.state / "jobs")], ["ffmpeg", "-i", "pipe:0", "out/a.mp4"]]
        graph_file.write_text(json.dumps(graph))
        hidden = product_steps.NOT_SHOWN
        told = product_steps.told(types_context(self), self_plan(self), {"capabilities": ["unit-scene-a"]}, self.directory / "authoring")
        self.assertEqual(told["replay"][0]["commands"], [["./build/scene_a", "32", hidden, hidden, "/usr/bin/env", hidden],
                                                         ["ffmpeg", "-i", "pipe:0", "out/a.mp4"]])
        self.assertEqual(product_steps.shown(["a", 3, "x=/p/q", "/p", "/pq"], ["/p"]), ["a", 3, hidden, hidden, hidden])
        self.assertEqual(ledger.candidate(film.read_state(self.config)) is not None, first is not None)

    def test_what_the_original_runs_is_counted_and_a_call_is_told_the_functions_of_its_unit_that_did_not_run(self):
        from nanolize import product_coverage
        if not shutil.which("gcov"):
            self.skipTest("needs the compiler's gcov")
        first = self.frozen({"unit-shared": {"implement": ["ease"]}})
        counted = self.call("collect_product_coverage")
        # The command that is delivered is the one that is measured, not the quick one the job compares by
        # while it works (the sample declares both, and no space).
        self.assertEqual((counted["outcome"], counted["command"], counted["commands"]), ("done", "film", ["film"]), counted)
        self.assertNotIn("left_out", counted)
        hints = json.loads((self.directory / "product" / "coverage.json").read_text())
        # The sample's shared header has one function no scene calls ("an easing curve of an earlier cut").
        self.assertEqual([item["name"] for item in hints["unrun"]["src/common.h"]], ["ease"])
        self.assertEqual((hints["languages"]["c"], hints["command"], hints["commands"]), (True, "film", ["film"]))
        # The lines of each file, where the counts say them, and how many ranges of them never ran.
        self.assertIsInstance(hints["lines"], dict)
        self.assertEqual(counted["ranges"], sum(len(product_coverage.ranges(found)) for found in hints["lines"].values()))
        self.assertIn("render.sh", hints["nothing_for"])  # a shell script: nothing is counted for it
        self.assertEqual(counted["unrun"], sum(len(found) for found in hints["unrun"].values()))
        self.assertIn("product_coverage", self.codes())
        # The step rendered the original and made no candidate: the job holds what it held.
        self.assertEqual(ledger.candidate(film.read_state(self.config)), first)
        # A call for the unit is told the name, and the function's lines as its file stands, with their text; a
        # unit of which nothing can be said is told that.
        self.call("run_agent", role="implement", capabilities=["unit-shared"])
        self.assertEqual(self.seen("unit-shared", "implement", 1)["product"]["unit"],
                         {"ids": ["unit-shared"], "files": ["src/common.h"], "unrun": {"src/common.h": ["ease"]},
                          "unrun_lines": {"src/common.h": [{"lines": [20, 22], "text": [
                              "static inline double ease(double t) {", "return t * t * (3.0 - 2.0 * t);", "}"]}]}})
        self.assertEqual(self.call("save_candidate", reason="The shared header, smaller")["outcome"], "done")
        self.call("run_agent", role="implement", capabilities=["unit-driver"])
        told = self.seen("unit-driver", "implement", 1)["product"]["unit"]
        self.assertIn("render.sh", told["unknown"])
        self.assertNotIn("line", json.dumps(told))

    def test_a_counting_render_that_gives_nothing_leaves_no_hints_and_never_fails_the_job(self):
        from nanolize import product_runs
        first = self.frozen({})
        target = self.directory / "product" / "coverage.json"
        rendered = lambda **row: {"renders": {"coverage-film": {"commands": {"film": row}, **row.pop("more", {})}}}
        cases = {
            "the batch rendered nothing": ({"reason": "sandbox_missing", "renders": {}}, "sandbox_missing"),
            "the export could not be made": ({"renders": {"coverage-film": {"reason": "export_unavailable"}}}, "export_unavailable"),
            "the build failed with the counting": (rendered(status="build_failed"), "build_failed"),
            "the render ran out of time": (rendered(status="timed_out", reason="budget_exhausted"), "timed_out"),
            "the counts were not written": (rendered(status="rendered", more={"coverage": {"unrun": {}, "languages": {"c": False, "python": False}, "nothing_for": []}}), "no_counts"),
            "the counts could not be read": (rendered(status="rendered", more={"coverage_error": "OSError: gone"}), "no_counts"),
        }
        for name, (answer, reason) in cases.items():
            with self.subTest(name), patch.object(product_runs, "send", return_value=answer):
                target.parent.mkdir(exist_ok=True)
                target.write_text("{}")  # of an earlier call: it goes
                self.assertEqual(self.call("collect_product_coverage"),
                                 {"outcome": "none", "reason": reason, "left_out": {"film": reason}})
                self.assertFalse(target.exists())
        with patch.object(product_runs, "send", side_effect=RuntimeError("the node is away")):
            self.assertEqual(self.call("collect_product_coverage"),
                             {"outcome": "none", "reason": "render_unavailable", "left_out": {"film": "render_unavailable"}})
        self.assertEqual(self.codes().count("product_coverage_none"), len(cases) + 1)
        self.assertNotIn("product_coverage", self.codes())
        # A job whose units own no file of a language that is counted is not rendered for at all.
        with patch.object(product_runs, "send") as sent, patch.object(product_steps, "owned_files", return_value={"render.sh"}):
            self.assertEqual(self.call("collect_product_coverage"), {"outcome": "skipped", "reason": "no_counted_language"})
        sent.assert_not_called()
        # Nothing of the job changed, and a call is told nothing of what ran.
        self.assertEqual(ledger.candidate(film.read_state(self.config)), first)
        self.call("run_agent", role="implement", capabilities=["unit-shared"])
        self.assertEqual(self.seen("unit-shared", "implement", 1)["product"]["unit"], {"ids": ["unit-shared"], "files": ["src/common.h"]})
        spec = job_tools.lookup("collect_product_coverage")
    def test_copies_among_the_files_become_one_line_that_includes_the_other_and_the_film_stays(self):
        # The original holds the shared header twice, and the second scene includes the copy.
        (self.root / "src" / "extra").mkdir()
        shutil.copy2(self.root / "src" / "common.h", self.root / "src" / "extra" / "common.h")
        product_sample.edit(self.root, "src/scene_b.c", '#include "common.h"', '#include "extra/common.h"')
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "A copy of the shared header")
        units = [{**unit, "paths": [*unit["paths"], "src/extra/common.h"]} if unit["id"] == "unit-shared" else unit
                 for unit in film.FILM_UNITS]
        with patch.object(film, "FILM_UNITS", units):
            first = self.frozen({})
        self.assertIn("src/extra/common.h", self.files(first))
        merged = self.call("merge_identical_files", reason="The copies among the files")
        self.assertEqual((merged["outcome"], merged["files"], merged["kept"]), ("done", ["src/extra/common.h"], ["src/common.h"]), merged)
        held, before = self.files(merged["candidate_id"]), self.files(first)
        self.assertEqual(held["src/extra/common.h"], '#include "../common.h"\n')
        self.assertEqual({name for name in held if held[name] != before[name]}, {"src/extra/common.h"})
        record = next(item for item in ledger.candidates(film.read_state(self.config)) if item["id"] == merged["candidate_id"])
        self.assertEqual((record["made"]["by"], record["made"]["mode"], record["made"]["files"]), ("copies", "product_copies", 1))
        self.assertEqual((merged["ties"], record["made"]["ties"]), ([], []))  # a copy inside one unit ties no unit
        self.assertEqual((self.directory / "worktree" / "src" / "extra" / "common.h").read_text(), '#include "../common.h"\n')
        # The film is the same: the step shows nothing of that itself, the comparison does.
        self.assertEqual(self.call("compare_product", tier="probe")["outcome"], "identical")
        # Nothing is left to merge: no candidate is made.
        again = self.call("merge_identical_files", reason="Once more")
        self.assertEqual(again, {"outcome": "unchanged", "files": [], "kept": []})
        self.assertEqual(ledger.candidate(film.read_state(self.config)), merged["candidate_id"])

    def test_a_copy_in_another_unit_ties_that_unit_to_the_kept_file_s_and_a_merge_the_units_forbid_is_not_made(self):
        from nanolize import product_manifest
        # The copy of the shared header belongs to the second scene's unit, which includes it.
        (self.root / "src" / "extra").mkdir()
        shutil.copy2(self.root / "src" / "common.h", self.root / "src" / "extra" / "common.h")
        product_sample.edit(self.root, "src/scene_b.c", '#include "common.h"', '#include "extra/common.h"')
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "A copy of the shared header")
        units = [{**unit, "paths": [*unit["paths"], "src/extra/common.h"]} if unit["id"] == "unit-scene-b" else unit
                 for unit in film.FILM_UNITS]
        with patch.object(film, "FILM_UNITS", units):
            first = self.frozen({})
        # Only the merges that the units allow are made (product_manifest.tied: one that would make units need
        # each other in a ring is left out). Asked with the units as the order layers them; with none allowed,
        # the job is as it was.
        with patch.object(product_manifest, "tied", side_effect=lambda units, merges: (units, [])) as asked:
            self.assertEqual(self.call("merge_identical_files", reason="The copies"), {"outcome": "unchanged", "files": [], "kept": []})
        given, merges = asked.call_args.args
        self.assertEqual({unit["id"]: (unit["files"], unit["depends_on"]) for unit in given},
                         {"unit-shared": (["src/common.h"], []), "unit-driver": (["render.sh", "tools/score.py"], []),
                          "unit-scene-a": (["src/scene_a.c"], ["unit-shared"]),
                          "unit-scene-b": (["src/extra/common.h", "src/scene_b.c"], ["unit-shared"])})
        self.assertEqual([(item["replace"], item["keep"]) for item in merges], [("src/extra/common.h", "src/common.h")])
        self.assertEqual(ledger.candidate(film.read_state(self.config)), first)
        # Made: the result and the candidate's record say which unit needs which since.
        merged = self.call("merge_identical_files", reason="The copies among the files")
        tie = [{"file": "src/extra/common.h", "unit": "unit-scene-b", "needs": "unit-shared"}]
        self.assertEqual((merged["outcome"], merged["files"], merged["ties"]), ("done", ["src/extra/common.h"], tie), merged)
        record = next(item for item in ledger.candidates(film.read_state(self.config)) if item["id"] == merged["candidate_id"])
        self.assertEqual(record["made"]["ties"], tie)
        self.assertEqual(self.call("compare_product", tier="probe")["outcome"], "identical")

    def test_the_authors_of_a_job_with_a_space_are_told_the_argument_and_its_values_and_no_value_the_job_drew(self):
        from nanolize import product_space
        stated = {"argv": ["./render.sh", "{value}"], "outputs": ["out/film-{value}.mp4"], "range": {"from": 32, "to": 126, "step": 8}}
        self.frozen({"unit-scene-a": {"implement": ["header_a"], "repair": ["nothing"]}},
                    block={**json.loads(product_sample.PRODUCT.read_text()), "space": {**stated, "cpus": 1, "timeout": 120}})
        block = self.config["product"]
        drawn = product_space.draw(block, product_space.secret(self.directory, make=False))
        self.assertEqual((len(drawn), set(drawn) <= set(range(40, 121, 8)) - {64}), (2, True), drawn)
        self.call("run_agent", role="implement", capabilities=["unit-scene-a"])
        prompt = self.prompt("unit-scene-a", "implement", 1)
        # The prompt names the documented argument and the values the block allows, and that the film is compared
        # at values of it nobody is told ...
        self.assertIn("\n" + rewrite.space_words(stated) + "\n", prompt)
        self.assertIn('The command is ["./render.sh", "{value}"]', prompt)
        self.assertIn("a whole number from 32 to 126, counted from 32 in steps of 8", prompt)
        # ... and nothing of the values this job drew: not in the prompt, and no path of them in the contract or
        # the feedback of the call (a bare number there may be a count or a time).
        self.assertEqual(product_space.named(prompt, block, drawn), [])
        contract = json.loads((self.directory / "authoring" / ".nanolize-rewrite" / "contract.json").read_text())
        self.assertEqual(contract["product"]["space"], stated)
        written = json.dumps([contract, self.seen("unit-scene-a", "implement", 1)])
        self.assertEqual([item for item in product_space.named(written, block, drawn) if "/" in item], [])
        # The repair of a unit reads the same prompt.
        self.assertEqual(self.call("save_candidate", reason="Scene A, smaller")["outcome"], "done")
        observed = {"kind": "product", "tier": "full", "candidate": ledger.candidate(film.read_state(self.config)),
                    "match": "exact", "outcome": "different", "commands": [
                        {"id": "film", "tier": "full", "status": "identical", "bytes_equal": True},
                        {"id": "hidden-1", "tier": "hidden", "status": "different", "bytes_equal": False}]}
        with patch.object(ledger, "current", return_value=(None, observed)):
            self.call("run_agent", role="repair", capabilities=["unit-scene-a"])
        again = self.prompt("unit-scene-a", "repair", 1)
        self.assertEqual(again, prompt)
        self.assertEqual(self.seen("unit-scene-a", "repair", 1)["product_difference"]["hidden_differing"], 1)
        self.assertEqual(product_space.named(json.dumps(self.seen("unit-scene-a", "repair", 1)["product_difference"]), block, drawn), [])

    def test_a_job_without_copies_is_left_as_it_was_and_another_job_has_no_such_step(self):
        first = self.frozen({})
        drafts = {path.relative_to(self.directory / "authoring").as_posix(): path.read_bytes()
                  for path in (self.directory / "authoring").rglob("*") if path.is_file()}
        self.assertEqual(self.call("merge_identical_files", reason="The copies"), {"outcome": "unchanged", "files": [], "kept": []})
        self.assertEqual(ledger.candidate(film.read_state(self.config)), first)
        self.assertEqual({path.relative_to(self.directory / "authoring").as_posix(): path.read_bytes()
                          for path in (self.directory / "authoring").rglob("*") if path.is_file()}, drafts)
        # Not touched at all: a draft that is not saved yet stays a draft (the step that finds nothing to merge
        # does not make the drafts the candidate's first, as it does before it merges).
        draft = self.directory / "authoring" / "src" / "scene_a.c"
        draft.write_text(draft.read_text() + "/* not saved yet */\n")
        self.assertEqual(self.call("merge_identical_files", reason="The copies"), {"outcome": "unchanged", "files": [], "kept": []})
        self.assertTrue(draft.read_text().endswith("/* not saved yet */\n"))
        self.assertEqual(ledger.candidate(film.read_state(self.config)), first)
        spec = job_tools.lookup("merge_identical_files")
        self.assertEqual((job_tools.offered(spec, {}), job_tools.offered(spec, self.config), spec.stage), (False, True, "rewrite"))

    def test_a_workspace_s_kept_file_is_the_original_s_again_before_it_is_saved(self):
        first = self.frozen({"unit-scene-a": {"implement": ["header_a ease"]}, "unit-scene-b": {"implement": ["header_b"]}})
        with patch.object(product_steps, "kept_files", return_value={"src/common.h"}):
            merged = self.group("unit-scene-a", "unit-scene-b")
        self.assertEqual(merged["outcome"], "done", merged)
        held, before = self.files(merged["candidate_id"]), self.files(first)
        self.assertEqual(held["src/common.h"], before["src/common.h"])  # the kept file an author changed is back
        self.assertNotIn("Scene A, two travelling waves", held["src/scene_a.c"])
        # Already in the workspace's own candidate: what a workspace is saved as is what a later workspace builds with.
        own = self.files(merged["requests"][0]["candidate_id"])
        self.assertEqual(own["src/common.h"], before["src/common.h"])
        self.assertNotIn("Scene A, two travelling waves", own["src/scene_a.c"])


class OrdinaryGroupTests(ProductJob, unittest.TestCase):
    """The same group in a job that is no product job, with the parallel mode on."""
    ON = {"policy": {"parallel": {"enabled": True}}}

    def held(self, candidate_id):
        archive = self.job_dir / "candidates" / candidate_id
        return {name: (archive / name).read_bytes() for name in self.record(candidate_id)["archive"]["files"]}

    def test_a_merge_of_another_job_deletes_no_file(self):
        self.start(product=False, max_attempts=4, **self.ON)
        self.call("run_agent", instructions="trim other")
        first = self.call("save_candidate", reason="An implementation")["candidate_id"]
        merged = self.call("run_parallel_agents", group="split", reason="One layer of units", requests=[
            {"role": "implement", "capabilities": [unit], "instructions": instructions}
            for unit, instructions in (("core", "new"), ("extra", "drop"))])
        self.assertEqual(merged["outcome"], "done", merged)
        self.assertNotIn("removed", merged)
        self.assertEqual([item["path"] for item in merged["deleted"]], ["extra.py"])  # listed, and still there
        self.assertEqual(sorted(self.held(merged["candidate_id"])), ["core.py", "extra.py", "helper.py"])
        self.assertEqual(self.record(merged["candidate_id"])["made"]["parts"][0]["changed_since"], first)


class ToldTests(ProductJob, unittest.TestCase):
    FORBIDDEN = ("author.prompt.sources", "author.prompt.conduct", "author.contract.instructions",
                 "author.policy.objective", "author.prompt.original_overlap", "author.prompt.original_overlap_reported",
                 "author.prompt.build", "author.prompt.compiled_files", "author.prompt.verifier_files",
                 "author.prompt.controller_job", "author.prompt.selfcheck")

    def test_the_prompt_is_the_product_job_s_own_and_holds_nothing_of_a_rewrite(self):
        text = rewrite.author_prompt("/workspace", "/workspace/.nanolize-rewrite/contract.json", product=True,
                                     python="/python", feedback_path="/workspace/.nanolize-rewrite/feedback.json",
                                     controller=True, overlap="OVERLAP", build="BUILD", performance=True,
                                     verifier_files=True, scoped=True, graph=True)
        for name in ("author.product.fidelity", "author.product.rules", "author.product.conduct"):
            self.assertIn(prompts.text(name), text)
        self.assertIn(rewrite.product_running("/python"), text)
        self.assertIn(rewrite.product_task(), text)
        self.assertIn("/python -P -m nanolize count-tokens .", text)
        self.assertTrue(text.startswith("Make one unit of this project smaller without changing what the project renders."))
        self.assertIn("Behavior feedback: /workspace/.nanolize-rewrite/feedback.json", text)
        policy = [item["requirement"] for item in prompts.policy()["requirements"]]
        for words in (*(prompts.text(name) for name in self.FORBIDDEN), *policy, "OVERLAP", "BUILD",
                      "Write your own implementation", "Do not copy", "do not import or run", ".nanolize-rewrite/reference",
                      "lent", prompts.text("author.prompt.performance")):
            self.assertNotIn(words, text)
        # What was measured is said: the three rewrites that changed frames.
        for words in ("sqrt(u*u+v*v) written as hypot(u, v)", "x/w-0.5 written as (x-0.5*w)/w", "-march=native",
                      "the order in which numbers are drawn", "where they overflow", "the order of accumulations",
                      "how the work is divided among threads", "compare the outputs byte for byte"):
            self.assertIn(words, text)

    def test_another_job_s_prompt_has_no_word_of_a_product(self):
        text = rewrite.author_prompt("/workspace", "/workspace/contract.json", python="/python", controller=True)
        for words in ("renders", "Make one unit", "feedback.product", "product_other_unit", "kept_files"):
            self.assertNotIn(words, text)
        for name in ("author.product.fidelity", "author.product.running", "author.product.rules", "author.product.conduct"):
            self.assertNotIn(prompts.text(name)[:60], text)

    def test_the_workspace_s_contract_says_which_prompt_its_author_reads(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for mode, product in (("product", True), ("rewrite", False)):
            root = base / mode
            (root / ".nanolize-rewrite").mkdir(parents=True)
            (root / ".nanolize-rewrite" / "contract.json").write_text(json.dumps({"schema_version": 1, "mode": mode}))
            text = rewrite.runner_prompt(rewrite.runner_paths(root), controller=True, build="BUILD")
            self.assertEqual(text.startswith("Make one unit of this project smaller"), product)
            self.assertEqual("BUILD" in text, not product)

    # A space over the film's width, as a block declares one: 32, 40, ..., 120. Neither its end nor its step is a
    # value of it, and its first value is a declared command's, which is never drawn: no word of the declaration
    # can be a value a job drew.
    SPACE = {"argv": ["./render.sh", "{value}"], "outputs": ["out/film-{value}.mp4"], "range": {"from": 32, "to": 126, "step": 8}}

    def test_a_job_whose_product_declares_a_space_tells_its_author_the_argument_and_the_values_it_allows(self):
        from nanolize import product_contract, product_space
        where = ("/workspace", "/workspace/.nanolize-rewrite/contract.json")
        more = dict(product=True, python="/python", feedback_path="/workspace/.nanolize-rewrite/feedback.json")
        plain = rewrite.author_prompt(*where, **more)
        told = rewrite.author_prompt(*where, space=self.SPACE, **more)
        words = rewrite.space_words(self.SPACE)
        # The paragraph stands after the task, before what must stay as it is; the rest is every product job's prompt.
        self.assertIn(rewrite.product_task() + "\n" + words + "\n" + prompts.text("author.product.fidelity"), told)
        self.assertEqual(told.replace("\n" + words, ""), plain)
        # It names the command and the values the block allows, as the block declares them, and says what follows.
        for expected in ('The command is ["./render.sh", "{value}"] (an argument list; .nanolize-rewrite/contract.json states it '
                         'under product.space', "{value} in it is a whole number from 32 to 126, counted from 32 in steps of 8.",
                         "Which values it chose is told to nobody", "Do not fix the code to the declared values",
                         "read: what no allowed value needs", "is put back whole at the end",
                         "feedback.product.unit.unrun and unit.unrun_lines name did not run in the renders that were counted",
                         "You may run the command with any allowed value"):
            self.assertIn(expected, words)
        listed = rewrite.space_words({"argv": ["python", "film.py", "--seed={value}"], "outputs": ["out/s{value}.mp4"],
                                      "values": [1, 7, "x9"]})
        self.assertIn('The command is ["python", "film.py", "--seed={value}"] (', listed)
        self.assertIn("{value} in it is one of the values the block lists: 1, 7, x9.", listed)
        # No value a job could have drawn is in the prompt: for every value of the space, nothing of its command.
        block = product_contract.normalize({**json.loads(product_sample.PRODUCT.read_text()),
                                            "space": {**self.SPACE, "cpus": 1, "timeout": 120}})
        values = list(product_space.values(block["space"]))
        self.assertEqual((values[0], values[-1], len(values)), (32, 120, 12))
        self.assertEqual([value for value in values if product_space.named(told, block, [value])], [])
        self.assertEqual(product_space.named(told + " ./render.sh 48 wrote out/film-48.mp4", block, [48]),
                         ["48", "out/film-48.mp4"])  # (the search finds one that is there)
        # A job without a space reads what it read: the same prompt, with no word of a space; and no other job's
        # prompt reads the argument.
        self.assertEqual(rewrite.author_prompt(*where, space=None, **more), plain)
        for absent in ("product.space", "allowed value", "told to nobody", "{value}"):
            self.assertNotIn(absent, plain)
        self.assertEqual(rewrite.author_prompt("/w", "/w/contract.json", space=self.SPACE),
                         rewrite.author_prompt("/w", "/w/contract.json"))

    def test_the_contract_of_a_job_with_a_space_states_it_as_the_block_does_and_its_workspace_s_prompt_names_it(self):
        plan, base = self.plan(space={**self.SPACE, "samples": 2, "cpus": 1, "timeout": 120})
        rewrite.make_workspace(base / "authoring", plan)
        contract = base / "authoring" / ".nanolize-rewrite" / "contract.json"
        body = candidates.read(contract)
        # The command, the files it writes and the values it allows: not how many the job draws, nor what a
        # hidden render may take.
        self.assertEqual(body["product"]["space"], self.SPACE)
        self.assertEqual(list(body["product"]), ["kind", "build", "env", "commands", "space", "units"])
        text = rewrite.runner_prompt(rewrite.runner_paths(base / "authoring"), controller=True)
        self.assertIn("\n" + rewrite.space_words(self.SPACE) + "\n", text)
        # A space that the contract does not state as a contract does is no space to the prompt: no word of it,
        # rather than a prompt that cannot be made.
        plain = rewrite.author_prompt(str(base / "authoring"), str(contract), product=True)
        for other in ({"argv": ["./render.sh", "{value}"]}, {**self.SPACE, "range": {"from": 32, "to": 126}},
                      {**self.SPACE, "values": [1, 2]}, {"argv": "./render.sh {value}", "values": [1, 2]},
                      {"argv": ["./render.sh", "{value}"], "values": []}, "32..126", None):
            with self.subTest(other=other):
                contract.write_text(json.dumps({**body, "product": {**body["product"], "space": other}}))
                self.assertEqual(rewrite.runner_prompt(rewrite.runner_paths(base / "authoring")), plain)
        contract.write_text(json.dumps({**body, "product": {**body["product"], "space": {"argv": ["a", "{value}"], "values": [3, "b"]}}}))
        self.assertIn('The command is ["a", "{value}"] (', rewrite.runner_prompt(rewrite.runner_paths(base / "authoring")))

    def plan(self, space=None):
        """The plan of a product manifest over the files the sample's render reads: three units and the
        driver, the film's two commands, a build step and an environment (and ``space``, where given)."""
        from nanolize.capabilities import plan_capabilities
        base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        product_sample.project(base / "film", commit=False)
        for name in product_sample.UNUSED:
            (base / "film" / name).unlink()
        for arguments in (("init", "--quiet", "--initial-branch=main"), ("add", "--all"),
                          ("-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid", "commit", "--quiet",
                           "--message", "The film")):
            subprocess.run(["git", *arguments], cwd=base / "film", check=True, capture_output=True)
        block = {**json.loads(product_sample.PRODUCT.read_text()), "build": [{"argv": ["true"], "timeout": 60}],
                 "env": {"THREADS": "1"}, **({"space": space} if space else {})}
        manifest = {"schema_version": 1, "name": "Film", "goal": "Render the film", "checks": [], "product": block,
                    "capabilities": [
                        {"id": "product", "label": "The film", "required": True},
                        {"id": "unit-shared", "label": "Shared", "parent": "product", "paths": ["src/common.h"]},
                        {"id": "unit-scene-a", "label": "Scene A", "parent": "product", "paths": ["src/scene_a.c"],
                         "depends_on": ["unit-shared"]},
                        {"id": "unit-scene-b", "label": "Scene B", "parent": "product", "paths": ["src/scene_b.c"],
                         "depends_on": ["unit-shared"]},
                        {"id": "unit-driver", "label": "Driver", "parent": "product",
                         "paths": ["render.sh", "tools/score.py"]}]}
        return plan_capabilities(base / "film", manifest), base

    def test_the_contract_states_the_product_and_the_units_and_nothing_of_a_rewrite(self):
        plan, base = self.plan()
        self.assertTrue(rewrite.product_plan(plan))
        record = rewrite.make_workspace(base / "authoring", plan)  # as a seal makes the job's workspace
        body = candidates.read(base / "authoring" / ".nanolize-rewrite" / "contract.json")
        self.assertEqual(body, json.loads(json.dumps(rewrite.contract(plan))))
        self.assertEqual((body["mode"], record["mode"]), ("product", "rewrite"))
        self.assertEqual([(command["id"], command["tier"], command["argv"], command["outputs"])
                          for command in body["product"]["commands"]],
                         [("film-small", "probe", ["./render.sh", "32"], ["out/film-32.mp4"]),
                          ("film", "full", ["./render.sh"], ["out/film-64.mp4"])])
        self.assertEqual((body["product"]["build"], body["product"]["env"], body["product"]["kind"]),
                         ([{"argv": ["true"], "timeout": 60}], {"THREADS": "1"}, "video"))
        self.assertEqual(body["product"]["units"], [
            {"id": "unit-shared", "depends_on": [], "files": ["src/common.h"]},
            {"id": "unit-scene-a", "depends_on": ["unit-shared"], "files": ["src/scene_a.c"]},
            {"id": "unit-scene-b", "depends_on": ["unit-shared"], "files": ["src/scene_b.c"]},
            {"id": "unit-driver", "depends_on": [], "files": ["render.sh", "tools/score.py"]}])
        # The plan's block names no accept, and the workspace is made before the seal: its contract states the
        # comparison no further than "as the job's seal settled it" (tests/test_product_authors.py, ContractTests).
        self.assertEqual(body["instructions"], [prompts.text("author.product." + name)
                                                for name in ("fidelity.settled", "rules", "conduct")])
        self.assertEqual(body["limitations"], [prompts.text("author.product.limitation")])
        for key in ("rewrite_policy", "behavior_obligations", "carried_files", "external_contract", "kept_files"):
            self.assertNotIn(key, body)
        self.assertEqual(list(body["product"]), ["kind", "build", "env", "commands", "units"])  # no space: none stated
        written = json.dumps(body)
        for words in ("Write your own implementation", "reference/", '"digest"', '"reference"', '"match"'):
            self.assertNotIn(words, written)
        # The author of that workspace reads the product job's prompt.
        text = rewrite.runner_prompt(rewrite.runner_paths(base / "authoring"), controller=True, build="BUILD")
        self.assertTrue(text.startswith("Make one unit of this project smaller"))
        self.assertNotIn("BUILD", text)
        self.assertEqual(text, rewrite.author_prompt(str(base / "authoring"), str(base / "authoring" / ".nanolize-rewrite" /
                                                                                  "contract.json"), product=True))
        # A file the job keeps as the original's is named, by its path alone.
        with patch("nanolize.capabilities.carried_paths", return_value=["fonts/title.ttf"]):
            self.assertEqual(rewrite.contract(plan)["kept_files"], ["fonts/title.ttf"])

    def test_the_plan_of_another_job_makes_the_contract_it_always_made(self):
        self.start(max_attempts=3)
        ordinary = rewrite.contract(candidates.read(self.job_dir / "plan.json"))
        self.assertEqual((ordinary["mode"], "product" in ordinary, "rewrite_policy" in ordinary), ("rewrite", False, True))
        self.assertEqual(candidates.read(self.authoring / ".nanolize-rewrite" / "contract.json"),
                         json.loads(json.dumps(ordinary)))

    def test_a_call_is_told_its_unit_and_what_the_freeze_recorded_of_it(self):
        self.start(max_attempts=3)
        self.call("start_from_original")
        shutil.copy2(self.authoring / "core.py", self.authoring / "core_copy.py")
        directory = self.job_dir / "product"
        directory.mkdir(exist_ok=True)
        (directory / "units.json").write_text(json.dumps([
            {"id": "core", "files": ["core.py"], "replay": [1, 3], "programs": ["build/core"]},
            {"id": "extra", "files": ["extra.py"], "replay": [2], "programs": ["build/extra"]}]))
        (directory / "graph.json").write_text(json.dumps({"steps": [
            {"id": 0, "commands": [["sh", "render.sh"]], "cwd": ".", "reads": [], "writes": [], "after": []},
            {"id": 1, "commands": [["cc", "-o", "build/core", "core.c"]], "cwd": ".", "reads": ["core.py"], "after": [0]},
            {"id": 2, "commands": [["cc", "-o", "build/extra", "extra.c"]], "cwd": ".", "after": [0]},
            {"id": 3, "commands": [["build/core", "24"], ["ffmpeg", "-i", "-", "out/a.mp4"]], "cwd": "", "after": [1]}]}))
        (directory / "segments.json").write_text(json.dumps([
            {"id": "seg-0", "path": "out/a.mp4", "step": 3, "output": "out/film.mp4", "stream": 0, "frames": [0, 23],
             "digest": "d" * 64, "sources": ["core.py"]},
            {"id": "seg-1", "path": "out/b.mp4", "step": 4, "output": "out/film.mp4", "stream": 0, "frames": [24, 47],
             "digest": "e" * 64, "sources": ["extra.py"]}]))
        (directory / "contract.json").write_text(json.dumps({"match": "tolerance", "commands": {"film": {"digest": "f" * 64}}}))
        self.call("run_agent", instructions="trim", capabilities=["core"])
        seen = self.seen(1)
        self.assertEqual(set(seen), {"controller_request", "product"})
        self.assertEqual(seen["controller_request"]["role"], "implement")
        product = seen["product"]
        self.assertEqual(product["note"], feedback_note())
        self.assertEqual(product["unit"], {"ids": ["core"], "files": ["core.py"]})
        self.assertEqual(product["replay"], [
            {"step": 1, "cwd": ".", "commands": [["cc", "-o", "build/core", "core.c"]]},
            {"step": 3, "cwd": ".", "commands": [["build/core", "24"], ["ffmpeg", "-i", "-", "out/a.mp4"]]}])
        self.assertEqual(product["segments"], [{"id": "seg-0", "output": "out/film.mp4", "frames": [0, 23]}])
        self.assertEqual(product["duplicates"], [["core.py", "core_copy.py"]])
        self.assertEqual(product["match"], "tolerance")
        # No digest of a segment or of a reference is in what an author is given.
        for digest in ("d" * 64, "e" * 64, "f" * 64):
            self.assertNotIn(digest, json.dumps(seen))

    def test_a_unit_is_told_its_own_recorded_steps_wherever_the_quick_command_stands_in_the_block(self):
        """The units' replay numbers the steps of every declared command through, in the block's order (the real
        product_trace.combine); the graph and the segments on record are the quick command's own. A block that
        declares its film first gave a unit the quick command's steps that carried the film's numbers."""
        from nanolize import product_trace
        self.start(max_attempts=3)
        self.call("start_from_original")
        directory = self.job_dir / "product"
        directory.mkdir(exist_ok=True)

        def recording(size, programs):
            """One command's own graph: its launcher, then a step for each program, in the order given."""
            steps = [{"id": 0, "after": [], "started": [], "commands": [["sh", "render.sh", size]], "cwd": "."}]
            steps += [{"id": number, "after": [0], "started": [program], "commands": [[program, size]], "cwd": "."}
                      for number, program in enumerate(programs, 1)]
            return {"schema": product_trace.SCHEMA, "steps": [dict(step, reads=[], writes=[]) for step in steps],
                    "launcher": {"commands": [["./render.sh"]], "cwd": ".", "reads": [], "writes": [], "probed": [],
                                 "started": [], "lists": [], "links": []},
                    "made": {}, "read": [], "probed": [], "written": [], "removed": [], "lists": [], "links": [], "dirs": [],
                    "unseen": [], "processes": len(steps), "orphans": 0}

        # The film runs the two programs in the other order than the quick command does: a number of the one is
        # another program's step in the other.
        graphs = {"film": recording("1080", ["build/extra", "build/core"]), "sample": recording("270", ["build/core", "build/extra"])}
        segments = [{"id": "seg-core", "step": 1, "output": "out/film.mp4", "frames": [0, 11], "sources": []},
                    {"id": "seg-extra", "step": 2, "output": "out/film.mp4", "frames": [12, 23], "sources": []}]

        def freeze(order):
            """What a freeze leaves for a block that declares the commands in ``order``; the quick one is ``sample``."""
            whole = product_trace.combine([graphs[name] for name in order])
            for name in order:
                (directory / "reference" / name).mkdir(parents=True, exist_ok=True)
                (directory / "reference" / name / "graph.json").write_text(json.dumps(graphs[name]))
            # As product_manifest.units cuts them: a unit's replay is the steps of the whole that start its program.
            (directory / "units.json").write_text(json.dumps([
                {"id": name, "files": [name + ".py"], "programs": ["build/" + name],
                 "replay": [step["id"] for step in whole["steps"] if "build/" + name in step["started"]]}
                for name in ("core", "extra")]))
            (directory / "graph.json").write_text(json.dumps({**graphs["sample"], "command": "sample"}))
            (directory / "segments.json").write_text(json.dumps(segments))
            (directory / "contract.json").write_text(json.dumps({
                "match": "exact", "block": {"commands": [{"id": name} for name in order]},
                "commands": {name: {"digest": "f" * 64} for name in order}}))
            return json.loads((directory / "units.json").read_text())

        own = {"replay": [{"step": 1, "cwd": ".", "commands": [["build/core", "270"]]}],
               "segments": [{"id": "seg-core", "output": "out/film.mp4", "frames": [0, 11]}]}
        # The film first: the quick command's steps are numbered after the film's three.
        self.assertEqual([unit["replay"] for unit in freeze(["film", "sample"])], [[2, 4], [1, 5]])
        self.call("run_agent", instructions="trim", capabilities=["core"])
        product = self.seen(1)["product"]
        self.assertEqual({key: product[key] for key in own}, own)
        from types import SimpleNamespace
        context = SimpleNamespace(job_dir=self.job_dir)
        sealed = json.loads((directory / "contract.json").read_text())
        recorded = json.loads((directory / "graph.json").read_text())
        self.assertEqual(product_steps.first_recorded(context, sealed, recorded), 3)
        # A declared command whose render left no graph: the freeze cut the units from the quick command's own.
        (directory / "reference" / "film" / "graph.json").write_text("{}")
        self.assertEqual(product_steps.first_recorded(context, sealed, recorded), 0)
        # The quick command first, as the manuals declare it: its numbers are the units' own, as they always were.
        self.assertEqual([unit["replay"] for unit in freeze(["sample", "film"])], [[1, 5], [2, 4]])
        self.assertEqual(product_steps.first_recorded(context, sealed | {"block": {"commands": [{"id": "sample"}, {"id": "film"}]}},
                                                      recorded), 0)
        self.call("run_agent", instructions="trim", capabilities=["core"])
        product = self.seen(2)["product"]
        self.assertEqual({key: product[key] for key in own}, own)
        # The prompt the session was started with is the product job's only where its contract says so: this
        # fixture's plan is an ordinary job's, and the feedback is what the job's configuration decides.
        self.assertIn("feedback.json", (self.authoring / ".nanolize-rewrite" / "prompt-1").read_text())

    def test_a_call_is_told_which_functions_of_its_unit_did_not_run_in_the_quick_render(self):
        self.start(max_attempts=3)
        self.call("start_from_original")
        directory = self.job_dir / "product"
        directory.mkdir(exist_ok=True)
        (directory / "coverage.json").write_text(json.dumps({
            "unrun": {"core.py": [{"name": "read_all", "line": 20}, {"name": "legacy", "line": 31}, {"line": 40}],
                      "extra.py": [{"name": "export_all", "line": 3}]},
            "languages": {"python": True}, "nothing_for": ["extra.py", "docs/notes.md"]}))
        self.call("run_agent", instructions="trim", capabilities=["core"])
        unit = self.seen(1)["product"]["unit"]
        # Names of the call's own unit, and no line: a line is a place in the original's file.
        self.assertEqual(unit, {"ids": ["core"], "files": ["core.py"], "unrun": {"core.py": ["read_all", "legacy"]}})
        said = feedback_note()
        self.assertIn("unit.unrun names, by file, the functions of the unit that did not run then", said)
        self.assertIn("These names and lines are a hint and no finding", said)
        self.assertIn("What decides is the film", said)
        files = {"core.py", "extra.py"}
        hints = json.loads((directory / "coverage.json").read_text())
        self.assertEqual(product_steps.unrun(hints, files), {"unrun": {"core.py": ["read_all", "legacy"], "extra.py": ["export_all"]},
                                                              "unknown": ["extra.py"]})
        # A file of which nothing can be said is named as that, and not as one whose every function ran.
        self.assertEqual(product_steps.unrun(hints, {"extra.py"}), {"unrun": {"extra.py": ["export_all"]}, "unknown": ["extra.py"]})
        self.assertEqual(product_steps.unrun({"unrun": {"core.py": []}, "nothing_for": []}, files), {})
        self.assertEqual(product_steps.unrun({}, files), {})
        self.assertEqual(product_steps.unrun({"unrun": ["core.py"], "nothing_for": "extra.py"}, files), {})  # no such shape
        many = {"unrun": {"core.py": [{"name": "f%d" % number} for number in range(300)]}}
        self.assertEqual(len(product_steps.unrun(many, files)["unrun"]["core.py"]), product_steps.MAX_UNRUN)

    def test_a_call_is_told_the_lines_of_its_unit_that_never_ran_with_their_numbers_and_their_text(self):
        self.start(max_attempts=3)
        self.call("start_from_original")
        lines = (self.root / "core.py").read_text().splitlines()
        self.assertGreaterEqual(len(lines), 2)
        directory = self.job_dir / "product"
        directory.mkdir(exist_ok=True)
        (directory / "coverage.json").write_text(json.dumps({
            "unrun": {}, "languages": {"python": True}, "nothing_for": [],
            "lines": {"core.py": {"never": [[1, 2]], "ran": [], "whole": []},
                      "extra.py": {"never": [[1, 1]], "ran": [], "whole": []}}}))
        self.call("run_agent", instructions="trim", capabilities=["core"])
        unit = self.seen(1)["product"]["unit"]
        # The lines of the call's own unit, as its file stands, each range with the text it is found again by.
        self.assertEqual(unit, {"ids": ["core"], "files": ["core.py"], "unrun_lines": {
            "core.py": [{"lines": [1, 2], "text": [line.strip() for line in lines[:2]]}]}})
        said = feedback_note()
        self.assertIn("unit.unrun_lines lists, by file, the ranges of lines whose code did not run then", said)
        self.assertIn("so find a range again by its text", said)

    def test_the_lines_are_found_by_their_text_in_a_file_that_changed_and_in_one_the_original_does_not_hold(self):
        class Original:
            files = {"a.c": "\n".join("int a%d(void) { return %d; }" % (number, number) for number in range(1, 13)),
                     "b.c": "\n".join("int b%d(void) { return %d; }" % (number, number) for number in range(1, 13))}

            def names(self):
                return set(self.files)

            def read(self, name):
                return self.files[name].encode() if name in self.files else None

        hints = {"lines": {"a.c": {"never": [[3, 4]], "ran": [[1, 2], [6, 6]], "whole": []},
                           "b.c": {"never": [[9, 11]], "ran": [[1, 2]], "whole": []}, "gone.c": {"never": [[1, 9]]}}}
        with tempfile.TemporaryDirectory() as drafts:
            drafts = Path(drafts)
            then = {name: text.splitlines() for name, text in Original.files.items()}
            (drafts / "a.c").write_text("\n".join(["// a line an author put first", *then["a.c"]]))
            (drafts / "b.c").write_text("\n".join(then["b.c"][:8] + ['#include "shared.h"']))
            (drafts / "shared.h").write_text("\n".join(then["b.c"][8:] + then["a.c"][1:5]))
            told = lambda files, passages=None: product_steps.lines_told(hints, files, drafts, Original(), passages)
            # a.c moved by one line; what b.c lost is no longer told of it.
            self.assertEqual(told({"a.c", "b.c"}), {"unrun_lines": {"a.c": [
                {"lines": [4, 5], "text": ["int a3(void) { return 3; }", "int a4(void) { return 4; }"]}]}})
            # A file the original does not hold: its passages are looked for in the files a record names for it ...
            passages = {"groups": [{"file": "shared.h", "files": ["a.c", "b.c"]}, {"file": 3}, "x"]}
            self.assertEqual([entry["lines"] for entry in told({"shared.h"}, passages)["unrun_lines"]["shared.h"]],
                             [[1, 3], [6, 7]])
            # ... and without a record in the call's own files, of which a.c is none here.
            self.assertEqual([entry["lines"] for entry in told({"shared.h", "b.c"})["unrun_lines"]["shared.h"]], [[1, 3]])
            self.assertEqual(told({"shared.h"}), {})
            # Beyond what one call is told, the file says how many ranges it left out.
            # Once a call has been told as many ranges as one call is told, its further files are not looked through.
            with patch.object(product_steps, "MAX_UNRUN_RANGES_CALL", 1):
                self.assertEqual({key: {name: len(found) for name, found in value.items()}
                                  for key, value in told({"a.c", "shared.h"}, passages).items()}, {"unrun_lines": {"a.c": 1}})
            # Of one file eighty ranges at most are told (the bound of the lines, not that of the differing frames),
            # the rest are counted.
            many = ["int f%d(void) { return %d; }" % (number, number) for number in range(1, 400)]
            Original.files["many.c"] = "\n".join(many)
            (drafts / "many.c").write_text("\n".join(many))
            apart = {"lines": {"many.c": {"never": [[number, number] for number in range(1, 400, 4)],
                                          "ran": [[number + 2, number + 2] for number in range(1, 396, 4)], "whole": []}}}
            found = product_steps.lines_told(apart, {"many.c"}, drafts, Original())
            self.assertEqual((len(found["unrun_lines"]["many.c"]), found["unrun_lines_more"]), (80, {"many.c": 20}))
            self.assertEqual((product_steps.MAX_UNRUN_RANGES, product_steps.MAX_UNRUN_RANGES_CALL, product_steps.MAX_RANGES), (80, 400, 20))
            self.assertEqual(product_steps.lines_told({}, {"a.c"}, drafts, Original()), {})
            # A file it came from of which the job kept no lines (its object left no counts): what stands in it
            # too is not told, and what stands in the other alone still is.
            less = {"lines": {"b.c": hints["lines"]["b.c"]}}
            self.assertEqual(product_steps.lines_told(less, {"shared.h"}, drafts, Original(), passages)["unrun_lines"]["shared.h"],
                             [{"lines": [1, 3], "text": ["int b9(void) { return 9; }", "int b10(void) { return 10; }",
                                                         "int b11(void) { return 11; }"]}])
            self.assertEqual(product_steps.lines_told({"lines": {"a.c": hints["lines"]["a.c"]}}, {"shared.h"}, drafts,
                                                      Original(), passages)["unrun_lines"]["shared.h"][0]["lines"], [6, 7])
            # The same passage in two files of the original, of which the job kept lines for one alone: in the
            # other it may have run, and the file that was made of both is told nothing of it.
            blend = "static int blend(int a, int b) {\n    int mixed = a * 3 + b;\n    return mixed / 4;\n}"
            Original.files.update({"c.c": blend, "d.c": blend})
            (drafts / "blend.h").write_text(blend)
            both = {"groups": [{"file": "blend.h", "files": ["c.c", "d.c"]}]}
            one = {"never": [[1, 3]], "ran": [], "whole": [[1, 4]]}
            self.assertEqual(product_steps.lines_told({"lines": {"d.c": one}}, {"blend.h"}, drafts, Original(), both), {})
            self.assertEqual([entry["lines"] for entry in product_steps.lines_told(
                {"lines": {"c.c": one, "d.c": one}}, {"blend.h"}, drafts, Original(), both)["unrun_lines"]["blend.h"]], [[1, 4]])
            # A file the original holds is looked for in itself, not in the call's other files; of one file at
            # most a few ranges are told, and a file too large to look through says nothing.
            (drafts / "b.c").write_text("\n".join(then["a.c"]))
            self.assertEqual(told({"a.c", "b.c"}).get("unrun_lines", {}).get("b.c"), None)
            (drafts / "b.c").write_text("\n".join(then["b.c"]))
            with patch.object(product_steps, "MAX_UNRUN_RANGES", 0):
                self.assertEqual(told({"b.c"}), {"unrun_lines_more": {"b.c": 1}})
            with patch.object(product_steps, "MAX_TEXT", 10):
                self.assertEqual(told({"b.c"}), {})
            # A file that was made of two, of which one cannot be looked through (it is too large): nothing is
            # told of it, though the other's lines are kept: what ran in the first may stand in it.
            Original.files["c.c"] = blend + "\n" + "// filler\n" * 200
            with patch.object(product_steps, "MAX_TEXT", 1000):
                self.assertEqual(product_steps.lines_told({"lines": {"c.c": {"never": [], "ran": [[1, 4]]}, "d.c": one}},
                                                          {"blend.h"}, drafts, Original(), both), {})
            # A carriage return alone ends a line, as it does for the compilers.
            (drafts / "a.c").write_text("// two lines\rof an author\n" + "\n".join(then["a.c"]))
            self.assertEqual([entry["lines"] for entry in told({"a.c"})["unrun_lines"]["a.c"]], [[5, 6]])
            # A line ends at a new line alone: a form feed in the file moves no number.
            (drafts / "a.c").write_text("\n".join(["// a line an author\x0cput first", *then["a.c"]]))
            self.assertEqual([entry["lines"] for entry in told({"a.c"})["unrun_lines"]["a.c"]], [[4, 5]])
            self.assertEqual(told({"missing.c", "gone.c"}), {})

    def test_a_job_that_recorded_nothing_tells_a_call_its_unit_alone(self):
        self.start(max_attempts=3)
        self.call("start_from_original")
        self.call("run_agent", instructions="trim", capabilities=["extra"])
        self.assertEqual(self.seen(1)["product"], {"note": feedback_note(),
                                                   "unit": {"ids": ["extra"], "files": ["extra.py"]}})

    def lent(self, n):
        return (self.authoring / ".nanolize-rewrite" / ("lent-" + str(n))).read_text()

    def test_a_call_of_a_product_job_is_lent_no_second_copy_of_the_original(self):
        self.start(max_attempts=3)
        self.call("start_from_original")
        self.call("run_agent", instructions="trim", capabilities=["core"])
        self.assertEqual(self.lent(1), "False")
        self.assertFalse((self.authoring / ".nanolize-rewrite" / "reference").exists())

    def test_a_call_of_another_job_is_lent_the_original_as_it_always_was(self):
        self.start(product=False, max_attempts=3)
        self.call("run_agent", instructions="trim", capabilities=["core"])
        self.assertEqual(self.lent(1), "True")

    def test_a_repair_is_told_what_differs_as_counts_and_positions(self):
        self.start(max_attempts=3)
        self.call("start_from_original")
        observed = {"kind": "product", "tier": "probe", "candidate": "candidate-1", "match": "exact", "outcome": "different",
                    "commands": [
                        {"id": "film-small", "tier": "probe", "status": "different", "bytes_equal": False, "difference": {
                            "equal": False, "outputs": ["out/film-32.mp4"], "segments": ["seg-1", "seg-0"],
                            "structure": [{"output": "out/film-32.mp4", "stream": 0, "fields": {"nb_frames": ["48", "47"]}}],
                            "streams": [{"output": "out/film-32.mp4", "stream": 0, "type": "video", "units": [48, 47],
                                         "equal": 24, "differs": [[24, 46]], "first": 24, "timing": []},
                                        {"output": "out/film-32.mp4", "stream": 1, "type": "audio", "units": [94, 94],
                                         "equal": 94, "differs": [], "first": None, "timing": []}],
                            "magnitude": {"frames": 47, "frames_differing": 23, "first": 24, "largest_mean": 3.5,
                                          "largest_step": 41}}},
                        {"id": "film", "tier": "full", "status": "not_built", "difference": {"build": {
                            "status": "failed", "where": [{"file": "core.py", "line": 2, "word": "error", "sha256": "a" * 64}]}}},
                        {"id": "other", "tier": "full", "status": "identical"}],
                    "tails": {"film": "cc: error: the original's words"}}
        directory = self.job_dir / "product"
        directory.mkdir(exist_ok=True)
        (directory / "units.json").write_text(json.dumps([{"id": "core", "files": ["core.py"], "replay": [3]}]))
        (directory / "graph.json").write_text(json.dumps({"steps": [{"id": 3, "commands": [["build/core"]], "cwd": "."}]}))
        (directory / "segments.json").write_text(json.dumps([
            {"id": "seg-0", "step": 3, "output": "out/film-32.mp4", "frames": [0, 23], "digest": "d" * 64, "sources": ["core.py"]},
            {"id": "seg-1", "step": 4, "output": "out/film-32.mp4", "frames": [24, 47], "digest": "e" * 64, "sources": ["extra.py"]}]))
        with patch.object(ledger, "current", return_value=(None, observed)):
            self.call("run_agent", role="repair", instructions="trim", capabilities=["core"])
        found = self.seen(1)["product_difference"]
        self.assertEqual(found["note"], product_steps.difference_note())
        self.assertEqual((found["match"], found["candidate"]), ("exact", "candidate-1"))
        self.assertEqual(found["commands"], [
            {"id": "film-small", "tier": "probe", "status": "different",
             "streams": [{"output": "out/film-32.mp4", "stream": 0, "type": "video", "units": [48, 47], "first": 24,
                          "count": 24, "differs": [[24, 46]]}],
             "fields": ["nb_frames"],
             "segments": [{"id": "seg-1", "frames": [24, 47], "own": False}, {"id": "seg-0", "frames": [0, 23], "own": True}],
             "largest": {"largest_mean": 3.5, "largest_step": 41, "frames_differing": 23}},
            {"id": "film", "tier": "full", "status": "not_built",
             "build": {"status": "failed", "where": [{"file": "core.py", "line": 2}]}}])
        # Nothing of the reference, of a property's value or of what a build printed is in it.
        written = json.dumps(self.seen(1))
        for words in ("d" * 64, "e" * 64, "a" * 64, "the original's words", '"48"', "bytes_equal"):
            self.assertNotIn(words, written)
        # A call that is no repair is told none of it, and a repair with no comparison on record neither.
        self.call("save_candidate", reason="A repair")
        with patch.object(ledger, "current", return_value=(None, observed)):
            self.call("run_agent", instructions="trim", capabilities=["core"])
        self.assertNotIn("product_difference", self.seen(2))

    HIDDEN = [  # rows of hidden values as a comparison saves them (product_space.row): numbers alone
        {"id": "hidden-1", "tier": "hidden", "status": "different", "bytes_equal": False, "seconds": 7.25, "difference": {
            "equal": False, "structure": 2, "segments": [], "magnitude": {"largest_mean": 9.5, "frames_differing": 23},
            "streams": [{"stream": 0, "type": "video", "units": [61, 59], "equal": 24, "differs": [[24, 58]], "first": 24}]}},
        {"id": "hidden-2", "tier": "hidden", "status": "identical", "bytes_equal": True},
        {"id": "hidden-3", "tier": "hidden", "status": "not_compared", "reason": "space_changed"},
        {"id": "hidden-4", "tier": "hidden", "status": "not_built", "difference": {"equal": False, "structure": 0, "streams": [],
                                                                                    "segments": [], "magnitude": {},
                                                                                    "build": {"status": "failed"}}}]

    def repair_after(self, commands):
        observed = {"kind": "product", "tier": "full", "candidate": "candidate-1", "match": "exact", "outcome": "different",
                    "commands": commands}
        with patch.object(ledger, "current", return_value=(None, observed)):
            self.call("run_agent", role="repair", instructions="trim", capabilities=["core"])
        number = int((self.authoring / ".nanolize-rewrite" / "count").read_text())
        return self.seen(number), (self.authoring / ".nanolize-rewrite" / ("prompt-" + str(number))).read_text()

    def test_a_repair_is_told_of_hidden_values_how_many_differ_and_nothing_else(self):
        self.start(max_attempts=4)
        self.call("start_from_original")
        declared = [{"id": "film", "tier": "full", "status": "identical", "bytes_equal": True}]
        seen, prompt = self.repair_after(declared + self.HIDDEN)
        # (A hidden row's structure is a count: reading it as the declared rows' list raised a TypeError here.)
        self.assertEqual(seen["product_difference"], {
            "note": product_steps.difference_note(), "match": "exact", "candidate": "candidate-1",
            "commands": [], "hidden_differing": 2})
        # One number. No name of a hidden command, no stream, no frame, no count of one, no time, not how each
        # ended: in the feedback (but for its two notes, which are the catalog's sentences) or in the prompt.
        told = {**seen, "product": {key: value for key, value in seen["product"].items() if key != "note"},
                "product_difference": {key: value for key, value in seen["product_difference"].items() if key != "note"}}
        for words in ("hidden-", "streams", "units", "61", "59", "58", "9.5", "7.25", "space_changed", "structure", "not_built",
                      "compared"):
            self.assertNotIn(words, json.dumps(told), words)
        for words in ("hidden-", "9.5", "7.25", "space_changed", "hidden_differing"):  # (the prompt is the same for every call)
            self.assertNotIn(words, prompt, words)
        self.assertEqual(told["product_difference"], {"match": "exact", "candidate": "candidate-1", "commands": [], "hidden_differing": 2})
        self.assertIn("hidden_differing, where it is there, is one number", product_steps.difference_note())
        # Beside a declared command that differs: its own rows as always, and the count.
        self.call("save_candidate", reason="A repair")
        differs = [{"id": "film", "tier": "full", "status": "different", "difference": {
            "streams": [{"output": "out/film.mp4", "stream": 0, "type": "video", "units": [48, 48], "equal": 47, "differs": [[3, 3]],
                         "first": 3}], "structure": []}}]
        seen, _ = self.repair_after(differs + self.HIDDEN[:2])
        self.assertEqual(seen["product_difference"]["hidden_differing"], 1)
        self.assertEqual([row["id"] for row in seen["product_difference"]["commands"]], ["film"])
        # Hidden values that all rendered the product, or were not compared, are not mentioned.
        self.call("save_candidate", reason="A repair")
        seen, _ = self.repair_after(differs + self.HIDDEN[1:3])
        self.assertNotIn("hidden_differing", seen["product_difference"])
        self.assertNotIn("hidden", json.dumps({key: value for key, value in seen["product_difference"].items() if key != "note"}))

    def events(self):
        return [event["message"] for event in json.loads((self.job_dir / "public.json").read_text())["events"]]

    def test_the_event_of_an_author_call_says_what_the_session_does_to_which_unit(self):
        self.start(max_attempts=4)
        self.call("start_from_original")
        self.call("run_agent", instructions="trim", capabilities=["core"])
        self.assertEqual(self.events()[-1], "An author session is making the unit core smaller in place, without changing what "
                                            "the project renders.")
        self.call("save_candidate", reason="The unit core, smaller")
        self.call("run_agent", role="repair", instructions="trim", capabilities=["core"])
        self.assertEqual(self.events()[-1], "An author session is correcting its change of the unit core, with which the product "
                                            "differed from the original's.")
        self.assertNotIn(authoring.EVENTS["implement"], self.events())
        self.assertNotIn(authoring.EVENTS["repair"], self.events())
        self.assertEqual(product_steps.call_event("implement", {"capabilities": ["a", "b"]}),
                         "An author session is making the units a, b smaller in place, without changing what the project renders.")
        self.assertIn("making the scope scope-2 smaller", product_steps.call_event("implement", {"scope": "scope-2"}))
        self.assertIn("making the selected units smaller", product_steps.call_event("implement", {}))

    def test_another_job_s_author_call_writes_the_event_it_always_wrote(self):
        self.start(product=False, max_attempts=3)
        self.call("run_agent", instructions="trim", capabilities=["core"])
        self.assertEqual(self.events()[-1], authoring.EVENTS["implement"])


if __name__ == "__main__":
    unittest.main()
