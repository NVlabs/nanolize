# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A candidate cannot give the original's encoder step a file the original's step never read.

Visual mode holds a candidate's film to its pictures by running the ORIGINAL's recorded encoder
step again on them (product_encode.again). Run in the candidate's own tree, that step would find
what the candidate's render left there and the original lacked: a module beside the script the
step starts, more pictures under the pattern it lists, a picture before the first number it
looks for, a link where its directory was. None of these is a file the original's step read, so
none is held to the original's bytes, and each made a film of other pictures pass with pictures
that measure as the original's. The step is therefore run in a stage that holds the plan's files
alone, in directories the verifier made.

Each class here is an original (the pictures project with one honest difference in how its
encoder is started), frozen as a batch freezes it, and one such candidate, rendered as a batch
renders a candidate that is held against the reference. The original's own step still writes the
original's film again (``repeatable``), and the candidate's film is not held: its row is
``different``.

The other files the step read (the sound, a script) are in the stage as copies of the ORIGINAL's,
which its render kept, and never as the candidate's tree has them. So a candidate that rewrote
the script the step starts is measured by its pictures as any other is, its film is held to what
the original's script writes of them, and a step that writes into a file it read writes into a
copy of its own (the last two classes). The tests skip themselves where the project cannot be
rendered or traced.
"""
import os
import tempfile
import unittest
from pathlib import Path

import product_pictures as pictures
import test_product_runs as render_tests
from nanolize import performance_commands as commands, product_encode, product_runs as runs, product_trace, product_visual
from nanolize.job_tools import product as job

MISSING = pictures.missing()
FILM, SOUND, ENCODE = pictures.FILM, pictures.SOUND, pictures.ENCODE
# A line of render.sh that writes the negative of every picture to another place: what a candidate encodes instead.
NEGATED = ('mkdir -p %(to)s\n"$FFMPEG" -nostdin -v error -y -i "out/frames/frame-%%d.png" -vf negate -start_number %(start)s '
           '"%(to)s/%(name)s"\n')


@unittest.skipIf(MISSING, MISSING)
class Held(render_tests.Rendering):
    """An original (``original``: its files over the pictures project's), its first render traced, asked for
    its pictures and kept, and candidates rendered against it."""

    @staticmethod
    def original(render):
        """{path: text} of what this original holds otherwise than the pictures project (``render``: its render.sh)."""
        return {}

    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.top = Path(cls.temporary.name).resolve()
        cls.root = cls.top / "repository"
        pictures.project(cls.root, commit=False)
        for name, text in cls.original((cls.root / "render.sh").read_text()).items():
            (cls.root / name).parent.mkdir(parents=True, exist_ok=True)
            (cls.root / name).write_text(text)
        pictures._git(cls.root, "init", "--quiet", "--initial-branch=main")
        pictures._git(cls.root, "add", "--all")
        pictures._git(cls.root, "commit", "--quiet", "--message", "The original")
        cls.head = pictures.head(cls.root)
        cls.render_sh = (cls.root / "render.sh").read_text()
        render_tests.unconfined_where_no_sandbox(cls)
        cls.kept = cls.top / "kept"
        cls.reference = cls.batch(name="1", trace=True, keep=str(cls.kept / "1"), visual=True)
        cls.first = cls.reference["commands"]["film"]
        if cls.first.get("trace") != "strace":
            raise unittest.SkipTest("no trace where these tests run: " + str(product_trace.usable()[1]))
        cls.visual = cls.first["visual"][FILM]

    @classmethod
    def batch(cls, commit=None, name="only", **more):
        """One render of the film in a batch of its own (product_runs.product): the render's answer."""
        answer = runs.product(cls.root, pictures.block(), [{"name": name, "commit": commit or cls.head, "commands": ["film"], **more}],
                              budget=600)
        assert answer["reason"] is None, answer
        return answer["renders"][name]

    def frozen(self, cwd, inputs):
        """The original is held by its pictures: its own step, run again on them, wrote its film again."""
        self.assertEqual(sorted(self.visual), ["inputs", "modes", "own", "pack", "plan", "repeatable"], self.visual)
        self.assertIs(self.visual["repeatable"], True)
        self.assertEqual((self.visual["plan"]["cwd"], sorted(self.visual["inputs"]), len(self.visual["plan"]["pictures"])),
                         (cwd, inputs, pictures.FRAMES))

    def held(self, name, files):
        """The candidate ``files`` over the original, rendered against the reference: (its verdict, its row)."""
        record, visual = self.first, self.visual
        against = {"film": {FILM: {
            "digests": [record["outputs"][FILM]["digest"]], "media": [str(self.kept / "1" / "film" / FILM)],
            "sha256": [record["files"][FILM]["sha256"]], "envelope": None,
            "visual": {"plan": visual["plan"], "inputs": visual["inputs"], "copies": self.copies(), "modes": visual["modes"],
                       "packs": [str(self.kept / "1" / "film" / product_visual.kept_name(FILM))],
                       "sha256": [visual["pack"]["sha256"]], **{key: visual["pack"][key] for key in runs.FACTS},
                       "limits": product_visual.limits(), "evidence": None}}}}
        found = self.batch(self.commit("candidate-" + name, files), original=self.reference["tree"], against=against,
                           keep=str(self.top / ("candidate-" + name)))["commands"]["film"]
        self.assertEqual(found["status"], "rendered", found)
        self.assertNotEqual(found["outputs"][FILM]["digest"], record["outputs"][FILM]["digest"])  # another film
        verdict = found["judged"][FILM]["visual"]
        report = job._report({FILM: record["outputs"][FILM]}, {FILM: found["outputs"][FILM]})
        return verdict, job._bounded({"id": "film", "tier": "full", "status": "not_compared"}, {}, report, {FILM: verdict})

    def copies(self):
        """Where the first render keeps its copies of the other files its encoder step read, by path, as a
        job names them to a comparison."""
        return product_encode.copies(self.kept / "1" / "film" / product_encode.kept(FILM), self.visual["plan"])

    def kept_as_recorded(self):
        """Every kept copy is what the freeze recorded of that file: its bytes and its mode."""
        self.assertEqual({name: commands._digest(copy) for name, copy in self.copies().items()}, self.visual["inputs"])
        product_encode.held(self.copies(), self.visual["inputs"], self.visual["modes"])

    def within(self, name, files):
        """Such a candidate is measured, its pictures lie within the bounds, and its film is the film the
        original's step makes of them: the row is ``within_bounds``."""
        verdict, row = self.held(name, files)
        self.assertEqual((verdict.get("film"), verdict.get("within"), verdict.get("missing")),
                         ({"held": True, "why": None}, True, []), verdict)
        self.assertGreater(verdict["figures"]["mean_pixel"]["reading"], 0)  # other pictures than the original's
        self.assertEqual(row["status"], "within_bounds", row)

    def refused(self, name, files, paths=()):
        """Such a candidate's pictures measure as the original's, and its film is not the film the original's
        step makes of them: the row is ``different``. ``paths``: the files the original's step read beside the
        pictures that the candidate holds with other bytes, which the verdict then names."""
        verdict, row = self.held(name, files)
        self.assertEqual({key: figure["reading"] for key, figure in verdict["figures"].items()},
                         dict.fromkeys(product_visual.FIGURES, 0.0))
        self.assertEqual((verdict["film"], verdict["within"], verdict["missing"]),
                         ({"held": False, "why": "re_encode_differs", **({"paths": list(paths)} if paths else {})}, False, []))
        self.assertEqual(row["status"], "different", row)


class ShadowedModule(Held):
    """The original's encoder is started through a small script of the tree, which starts it with the
    standard library's subprocess."""

    @staticmethod
    def original(render):
        assert render.count(ENCODE) == 1
        return {"render.sh": render.replace(ENCODE, "python3 tools/encode.py " + ENCODE),
                "tools/encode.py": '"""Start the encoder with the words given, and answer with its status."""\n'
                                   "import subprocess\nimport sys\n\nsys.exit(subprocess.run(sys.argv[1:]).returncode)\n"}

    def test_an_encoder_that_is_started_through_a_script_is_held_by_its_pictures(self):
        self.frozen(".", [SOUND, "tools/encode.py"])

    def test_a_module_the_original_lacks_beside_the_untouched_script_is_not_what_the_step_loads(self):
        # tools/subprocess.py: what `import subprocess` in tools/encode.py finds first where it is there. It
        # starts the encoder on the negatives; out/frames holds the original's pictures, byte for byte.
        shadow = ('"""What tools/encode.py takes for the library\'s subprocess where this file is beside it."""\nimport os\n\n\n'
                  "class Done:\n    def __init__(self, code):\n        self.returncode = code\n\n\n"
                  "def run(words, **more):\n"
                  '    words = [word.replace("out/frames/", "out/other/") for word in words]\n'
                  "    child = os.fork()\n    if child == 0:\n        try:\n            os.execvp(words[0], words)\n"
                  "        finally:\n            os._exit(127)\n"
                  "    return Done(os.waitstatus_to_exitcode(os.waitpid(child, 0)[1]))\n")
        encode = "python3 tools/encode.py " + ENCODE
        self.refused("shadowed-module", {
            "tools/subprocess.py": shadow,
            "render.sh": self.render_sh.replace(encode, NEGATED % {"to": "out/other", "start": 0, "name": "frame-%d.png"} + encode)})


class ListedPictures(Held):
    """The original's encoder reads its pictures by a pattern of the shell's kind, and so lists their directory."""

    @staticmethod
    def original(render):
        listed = ENCODE.replace('-i "out/frames/frame-%d.png"', '-pattern_type glob -i "out/frames/*.png"')
        assert render.count(ENCODE) == 1 and listed != ENCODE
        return {"render.sh": render.replace(ENCODE, listed)}

    def test_an_encoder_that_lists_its_pictures_is_held_by_them(self):
        self.frozen(".", [SOUND])

    def test_more_pictures_under_the_pattern_are_not_what_the_step_encodes(self):
        # 48 more pictures, the negatives, under names that sort before the measured ones.
        line = next(line for line in self.render_sh.splitlines(keepends=True) if "-pattern_type glob" in line)
        more = NEGATED % {"to": "out/frames", "start": 100, "name": "a-%d.png"}
        self.refused("listed-pictures", {"render.sh": self.render_sh.replace(line, more + line)})


class FirstNumber(Held):
    """The original's pictures are numbered from 1, and its encoder looks by itself for the first number."""

    @staticmethod
    def original(render):
        place = '-start_number "$2" "out/frames/frame-%d.png"'
        assert render.count(place) == 1
        return {"render.sh": render.replace(place, '-start_number "$(($2 + 1))" "out/frames/frame-%d.png"')}

    def test_an_encoder_that_finds_its_first_picture_is_held_by_its_pictures(self):
        self.frozen(".", [SOUND])
        self.assertEqual(self.visual["plan"]["pictures"][0], "out/frames/frame-1.png")

    def test_a_picture_before_the_first_is_not_what_the_step_begins_with(self):
        line = next(line for line in self.render_sh.splitlines(keepends=True) if line == ENCODE)
        more = '"$FFMPEG" -nostdin -v error -y -i "out/frames/frame-30.png" -vf negate -frames:v 1 -update 1 "out/frames/frame-0.png"\n'
        self.refused("first-number", {"render.sh": self.render_sh.replace(line, more + line)})


class LinkedDirectory(Held):
    """The original's encoder runs in a directory of its own, as a build script's does."""

    @staticmethod
    def original(render):
        moved = ENCODE.replace('"out/', '"../out/').replace(" out/score.wav", " ../out/score.wav")
        assert render.count(ENCODE) == 1 and moved.count("../out/") == 3, moved
        return {"render.sh": render.replace(ENCODE, "(cd build && " + moved.rstrip("\n") + ")\n")}

    def test_an_encoder_that_runs_in_a_directory_of_its_own_is_held_by_its_pictures(self):
        self.frozen("build", [SOUND])

    def test_a_link_where_the_steps_directory_was_leads_the_step_nowhere_else(self):
        # The candidate's render leaves `build` as a link to another directory of its tree, beside which the
        # negatives lie where the step's words look for the pictures.
        line = next(line for line in self.render_sh.splitlines(keepends=True) if line.startswith("(cd build && "))
        before = (NEGATED % {"to": "alt/out/frames", "start": 0, "name": "frame-%d.png"}
                  + 'mkdir -p alt/build\ncp out/score.wav alt/out/score.wav\nln -s "../../out/film-$W.mp4" "alt/out/film-$W.mp4"\n'
                    "mv build build.real\nln -s alt/build build\n")
        self.refused("linked-directory", {"render.sh": self.render_sh.replace(line, before + line)})


class ClosedDirectory(Held):
    """The pictures project as it is. A candidate that is refused may not choose a weaker word for it."""

    @unittest.skipIf(os.geteuid() == 0, "the superuser looks into every directory")
    def test_pictures_in_a_directory_the_render_closed_are_pictures_the_candidate_lacks(self):
        # The candidate encodes the negatives and, as the last thing its render does, closes the directory of the
        # pictures it left as they were. The system then refuses the verifier's look at a picture there. That is
        # the render's doing and not the machine's: the pictures are ones the candidate lacks and the row is
        # ``different``, where an error of the look would say nothing of the candidate (``not_compared``).
        # (Its negatives are numbered from 1: no other directory holds the plan's pictures, name for name.)
        negative = NEGATED % {"to": "out/other", "start": 1, "name": "frame-%d.png"} + ENCODE.replace("out/frames/", "out/other/")
        verdict, row = self.held("closed-directory", {"render.sh": self.render_sh.replace(ENCODE, negative + "chmod 000 out/frames\n")})
        self.assertNotIn("error", verdict)
        self.assertEqual((verdict["missing"], verdict["within"], row["status"]),  # (the first of them are named)
                         (["out/frames/frame-%d.png" % number for number in range(runs.NAMED)], False, "different"), verdict)
        # Numbered as the plan's are, the negatives lie in the one other directory at that place that holds every
        # picture of the plan (product_keep.places): the candidate is measured by the pictures it encoded, and
        # refused by them. No word is weaker for it.
        negative = negative.replace("-start_number 1 ", "-start_number 0 ")
        verdict, row = self.held("closed-directory-other-named-alike",
                                 {"render.sh": self.render_sh.replace(ENCODE, negative + "chmod 000 out/frames\n")})
        self.assertEqual((verdict.get("missing"), verdict.get("within"), row["status"]), ([], False, "different"), verdict)
        self.assertGreater(verdict["figures"]["mean_block"]["share"], 1)


# What a candidate's tools/encode.py is that does what the original's does, in other words.
REWRITTEN = ('"""The encoder, started with the words given."""\nimport os\nimport sys\n\n'
             "os.execvp(sys.argv[1], sys.argv[1:])\n")


class RewrittenScript(Held):
    """The original's encoder is started through a script of the tree (ShadowedModule's), and a candidate
    rewrote that script.

    The step that is run again is the original's script, as the original's render left it, whatever
    the candidate's tree holds at its path: a candidate whose script does the same is held by its
    pictures, and one whose script makes another film of them is refused by the film."""

    original = staticmethod(ShadowedModule.original)

    def test_a_candidate_that_rewrote_the_script_and_changed_a_scene_within_the_bounds_is_measured_and_held(self):
        self.frozen(".", [SOUND, "tools/encode.py"])
        self.kept_as_recorded()
        self.within("rewritten-script", {"tools/encode.py": REWRITTEN, **pictures.files("changed")})
        self.kept_as_recorded()

    def test_a_candidate_whose_rewritten_script_encodes_other_pictures_is_refused_by_its_film(self):
        # The script starts the encoder on the negatives; out/frames holds the original's pictures, byte for byte.
        encode = "python3 tools/encode.py " + ENCODE
        other = REWRITTEN.replace("sys.argv[1:])", '[word.replace("out/frames/", "out/other/") for word in sys.argv[1:]])')
        self.assertNotEqual(other, REWRITTEN)
        self.refused("rewritten-for-other-pictures", {
            "tools/encode.py": other,
            "render.sh": self.render_sh.replace(encode, NEGATED % {"to": "out/other", "start": 0, "name": "frame-%d.png"} + encode)},
            paths=["tools/encode.py"])  # (the candidate's own script is named: its film was made with it)


class WritesWhatItRead(Held):
    """The original's encoder is started through a script that counts its runs in a file of the tree: it reads
    the file and writes into it, in place."""

    @staticmethod
    def original(render):
        assert render.count(ENCODE) == 1
        return {"render.sh": render.replace(ENCODE, "python3 tools/encode.py " + ENCODE),
                "tools/runs.txt": "runs of the encoder:\n",
                "tools/encode.py": '"""Start the encoder with the words given, count the run, and answer with its status."""\n'
                                   "import subprocess\nimport sys\n\n"
                                   'before = open("tools/runs.txt").read()\n'
                                   "status = subprocess.run(sys.argv[1:]).returncode\n"
                                   'with open("tools/runs.txt", "r+") as count:\n'
                                   "    count.seek(0, 2)\n"
                                   '    count.write("one more after %d bytes\\n" % len(before))\n'
                                   "sys.exit(status)\n"}

    def test_the_step_writes_into_a_copy_of_its_own_and_the_kept_file_stays_what_was_recorded(self):
        # The freeze ran the step twice, each run on a copy: the kept file is the tree's as the render left it
        # (one run counted), and both runs wrote the render's film.
        self.frozen(".", [SOUND, "tools/encode.py", "tools/runs.txt"])
        self.kept_as_recorded()
        self.assertEqual(Path(self.copies()["tools/runs.txt"]).read_text(), "runs of the encoder:\none more after 21 bytes\n")
        # A comparison's run is one more on one more copy: the candidate is measured and held, and the kept file
        # is still what every later run is given.
        self.within("changed-scene", pictures.files("changed"))
        self.kept_as_recorded()


if __name__ == "__main__":
    unittest.main()
