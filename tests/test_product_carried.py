# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A film that its render encodes under another name and then carries into its declared place.

A render script often encodes to a scratch name and then moves, copies or wraps the film into
place (``ffmpeg ... out/work/film.mp4 && mv out/work/film.mp4 out/film.mp4``), or its driver
renames the file itself. The step that wrote the declared file then read no picture.
``product_encode.plan`` follows the film back to the step that read the pictures, the plan names
the file that step itself wrote (``film``), and ``product_encode.again`` reads the step's film
there. Nothing is recognised by a program's name: the freeze proves on the original, and every
comparison on a candidate, that the film in the declared place has the fingerprint of the film
the step writes (product_runs._pictures, _visual).

``plan`` is tested on graphs written here, one rule a test (the shapes are those a trace of the
pictures project gives, product_pictures), ``again`` on words written here, and the whole on
renders of the pictures project in each shape: moved, copied, wrapped again without encoding and
renamed by the launcher itself are planned, proved and held by their pictures, a candidate within
the bounds passes and one whose film is not the original step's film of its pictures is refused;
a film that is encoded again after it was encoded, or wrapped into another container, is not
held by its pictures. The tests that render skip themselves where the project cannot be rendered
or traced.

Why a film is not held by its pictures is said as it is (product_encode.WHYS, product_runs
._pictures): the pictures were removed before the render ended, the step read files outside the
tree, the film was joined from several files by a step that read no picture, it was changed
after it was encoded, or the encoder also read a file that was made from the pictures (two
passes). Each on a graph written here, on the graph of a log written here in strace's form
(what the trace itself says of a rename, a removal and a file outside the tree) and on a render.
"""
from __future__ import annotations

import errno
import itertools
import json
import tempfile
import time
import unittest
from pathlib import Path

from unittest.mock import patch

import product_pictures as pictures
import test_product_encode as encode_tests
import test_product_runs as render_tests
import test_product_trace as trace_tests
from nanolize import product_contract, product_encode as encode, product_keep, product_runs as runs, product_trace, product_visual
from nanolize.job_tools import product as job

MISSING = pictures.missing()
FILM, SOUND = pictures.FILM, pictures.SOUND
FRAMES, kinds, run, step, written = (encode_tests.FRAMES, encode_tests.kinds, encode_tests.run, encode_tests.step,
                                     encode_tests.written)
WORK = "out/work/film.mp4"  # where the encoder itself writes the film
ENCODER = [*encode_tests.ENCODER[:-1], WORK]
TABLE = "tables/grade.cube"


def carried(*carriers, stays=False, made=None, **more):
    """A graph written by hand: five pictures by one step, the sound by the next, a film of them
    at WORK by the third, and then the steps ``carriers``, each (what it read, what it wrote).
    The file a step wrote that a later one renamed is no file when the render ends (``stays``
    false: it is in no step's ``writes``), and the graph keeps what it was made from."""
    encoder = step(2, [*FRAMES, SOUND, TABLE], [WORK] if stays else [], runs=[run(ENCODER)])
    steps = [step(0, ["src/scene.c"], FRAMES, runs=[run(["./scene"])]),
             step(1, ["tools/score.py"], [SOUND], runs=[run(["python3", "tools/score.py", SOUND])]), encoder]
    files = {WORK: {"step": 2, "inputs": sorted([*FRAMES, SOUND, TABLE])}}
    for number, (reads, writes) in enumerate(carriers, 3):
        steps.append(step(number, reads, writes if number == len(carriers) + 2 or stays else [], runs=[run(["carry", *reads, *writes])]))
        files.update({name: {"step": number, "inputs": list(reads)} for name in writes})
    return written(*steps, made={**files, **(made or {})}, **more)


PLAN = {"step": 2, "cwd": ".",
        "runs": [{"argv": ENCODER, "program": "/usr/bin/ffmpeg", "cwd": ".", "env": {"set": {}, "unset": []},
                  "stdin": None, "stdout": None, "stderr": None, "exit": 0}],
        "channels": [], "pictures": FRAMES, "inputs": [SOUND, TABLE], "film": WORK}


class PlanTests(unittest.TestCase):
    def test_a_film_that_a_later_step_moved_copied_or_wrapped_into_place_is_followed_to_the_step_that_read_the_pictures(self):
        # ``mv``: the name the encoder wrote is gone when the render ends. ``cp`` and a second wrapping: it stays.
        for stays in (False, True):
            found = encode.plan(carried(([WORK], [FILM]), stays=stays), FILM, kinds)
            self.assertEqual(found, PLAN, stays)
        self.assertEqual(json.loads(json.dumps(PLAN)), PLAN)  # data, as every plan
        # A carrier that is a script of the tree read the script too: only what the RENDER wrote is followed.
        script = carried(([WORK, "tools/publish.sh"], [FILM]))
        self.assertEqual(encode.plan(script, FILM, kinds), PLAN)
        # The film's own step is the one that is planned, never the one that carried it: nothing of the carrier
        # is in the plan, and the encoder's own conditions are asked of the encoder.
        self.assertNotIn("carry", json.dumps(PLAN))
        unlike = carried(([WORK], [FILM]))
        unlike["steps"][3].update(replayable=False, why="A command of this step read words ...")
        self.assertEqual(encode.plan(unlike, FILM, kinds), PLAN)
        unlike["steps"][2].update(replayable=False, why="A command of this step read words ...")
        self.assertEqual(encode.plan(unlike, FILM, kinds), {"why": "no_encoder_command"})

    def test_a_film_its_step_wrote_in_the_declared_place_has_the_plan_it_had(self):
        direct = encode.plan(encode_tests.drawn(), FILM, kinds)
        self.assertNotIn("film", direct)
        self.assertEqual(sorted(direct), ["channels", "cwd", "inputs", "pictures", "runs", "step"])
        # ... also where a later step copied it elsewhere: the declared file is the step's own.
        also = encode_tests.drawn()
        also["steps"].append(step(3, [FILM], ["out/copy.mp4"], runs=[run(["cp", FILM, "out/copy.mp4"])]))
        also["made"]["out/copy.mp4"] = {"step": 3, "inputs": [FILM]}
        self.assertEqual(encode.plan(also, FILM, kinds), direct)

    def test_a_film_the_launcher_itself_renamed_into_place_is_followed_as_one_a_step_moved(self):
        # No step wrote the declared file: the graph says the launcher made it, from the one file it was renamed from.
        graph = carried(made={FILM: {"step": None, "inputs": [WORK]}})
        self.assertEqual([one["id"] for one in graph["steps"] if FILM in one["writes"]], [])
        self.assertEqual(encode.plan(graph, FILM, kinds), PLAN)
        # The launcher made it of several files of the render, or of none: no command encoded it.
        for inputs in ([WORK, SOUND], [], FRAMES):
            graph["made"][FILM] = {"step": None, "inputs": inputs}
            self.assertEqual(encode.plan(graph, FILM, kinds), {"why": "no_encoder_command"}, inputs)
        # A file on the way that the launcher itself wrote (or nothing that is known) is no command's film either.
        graph = carried((["out/draft.mp4"], [FILM]), made={"out/draft.mp4": {"step": None, "inputs": ["src/scene.c"]}})
        self.assertEqual(encode.plan(graph, FILM, kinds), {"why": "no_encoder_command"})

    def test_a_film_is_followed_through_several_files_and_through_no_more_than_carried(self):
        names = ["out/work/%d.mp4" % number for number in range(encode.CARRIED + 1)]

        def chain(length):
            hops = [([WORK], [names[0]])] + [([names[at]], [names[at + 1]]) for at in range(length - 2)]
            return carried(*hops, ([names[length - 2]] if length > 1 else [WORK], [FILM]))

        self.assertEqual(encode.plan(chain(2), FILM, kinds), PLAN)
        self.assertEqual(encode.plan(chain(encode.CARRIED), FILM, kinds), PLAN)
        self.assertEqual(encode.plan(chain(encode.CARRIED + 1), FILM, kinds), {"why": "no_encoder_command"})
        self.assertEqual(encode.CARRIED, 4)
        # Files that are made from each other in a ring end it too: no step is passed twice.
        ring = carried(([WORK], [FILM]))
        ring["made"][FILM] = {"step": 3, "inputs": ["out/a.mp4"]}
        ring["made"]["out/a.mp4"] = {"step": 3, "inputs": [FILM]}
        self.assertEqual(encode.plan(ring, FILM, kinds), {"why": "no_encoder_command"})
        # ... and so do two names that the launcher itself renamed to and fro, where no step is passed: CARRIED
        # counts the files, whoever carried them.
        fro = carried(made={FILM: {"step": None, "inputs": ["out/a.mp4"]}, "out/a.mp4": {"step": None, "inputs": [FILM]}})
        self.assertEqual(encode.plan(fro, FILM, kinds), {"why": "no_encoder_command"})

    def test_a_film_that_was_renamed_on_is_followed_by_what_the_graph_says_of_renames(self):
        # mv work/film.mp4 work/done.mp4; mv work/done.mp4 out/film.mp4: the entry of the name between says no more
        # what it was made from (a trace's graph: TraceTests), and the graph's ``renamed`` does.
        done = "out/work/done.mp4"
        twice = carried(([WORK], [done]), ([done], [FILM]), made={done: {"step": 3, "inputs": []}})
        self.assertNotIn("step", encode.plan(twice, FILM, kinds))
        self.assertEqual(encode.plan({**twice, "renamed": {done: WORK, FILM: done}}, FILM, kinds), PLAN)
        # A name that ``renamed`` gives and the render did not write is followed nowhere.
        self.assertNotIn("step", encode.plan({**twice, "renamed": {done: "src/film.mp4"}}, FILM, kinds))

    def test_only_a_file_that_is_a_film_or_is_gone_is_followed(self):
        # The step that wrote the film read ONE file of the render, and that file stands and is no film (the sound;
        # a list): it is not the film before it was carried, and its writer is not asked for pictures.
        for name in (SOUND, "out/list.txt"):
            graph = written(step(0, ["src/scene.c"], ["out/title.png"]), step(1, ["out/title.png"], [name]),
                            step(2, [name], [FILM]))
            self.assertEqual(encode.plan(graph, FILM, kinds), {"why": "film_joined"}, name)
            asked = []
            encode.plan(graph, FILM, lambda path: asked.append(path) or kinds(path))
            self.assertEqual(asked.count(name), 1)
        # One that is gone when the render has ended (it was moved on) is followed, and so is a film that stands.
        self.assertEqual(encode.plan(carried(([WORK], [FILM]), removed=[WORK]), FILM, gone(WORK)), PLAN)
        self.assertEqual(encode.plan(carried(([WORK], [FILM]), stays=True), FILM, kinds), PLAN)
        # One that is gone and that the render's keeper kept as something else than a film is not: the sound's
        # writer, which read a picture, is no encoder of this film.
        graph = written(step(0, ["src/scene.c"], ["out/title.png"]), step(1, ["out/title.png"], [SOUND]),
                        step(2, [SOUND], [FILM]), removed=[SOUND])
        self.assertEqual(encode.plan(graph, FILM, kinds), {"why": "film_joined"})

    def test_a_name_on_the_way_that_several_steps_wrote_is_followed_to_none_of_them(self):
        # A temporary name the render used more than once: the graph names its last writer alone, and nothing says
        # which of them wrote the film that was carried from there.
        graph = carried(([WORK], [FILM]), stays=True)
        self.assertEqual(encode.plan(graph, FILM, kinds), PLAN)
        graph["steps"].append(step(9, ["src/other.c"], [WORK], runs=[run(["./other", WORK])]))
        self.assertEqual(encode.plan(graph, FILM, kinds), {"why": "no_encoder_command"})
        # ... also where each film was moved on from that name, which then stands in no step's writes: the graph
        # says that two files were renamed from it.
        moved = carried(([WORK], [FILM]), removed=[WORK])
        self.assertEqual(encode.plan({**moved, "renamed": {FILM: WORK}}, FILM, gone(WORK)), PLAN)
        self.assertEqual(encode.plan({**moved, "renamed": {FILM: WORK, "out/b.mp4": WORK}}, FILM, gone(WORK)),
                         {"why": "no_encoder_command"})

    def test_a_film_that_was_made_from_several_files_of_the_render_is_not_followed(self):
        # The sound joined in by a second command; clips joined: no ONE file is the film before it was carried.
        joined = carried(([WORK, SOUND], [FILM]))
        self.assertEqual(encode.plan(joined, FILM, kinds), {"why": "film_joined"})
        clips = carried(([WORK, "out/b.mp4"], [FILM]), made={"out/b.mp4": {"step": 2, "inputs": FRAMES}})
        self.assertEqual(encode.plan(clips, FILM, kinds), {"why": "film_joined"})
        # ... and several steps that wrote the declared file are no one step, as before.
        twice = carried(([WORK], [FILM]))
        twice["steps"].append(step(4, [FILM], [FILM], runs=[run(["./faststart", FILM])]))
        self.assertEqual(encode.plan(twice, FILM, kinds), {"why": "no_encoder_command"})

    def test_the_step_that_read_the_pictures_is_the_first_on_the_way_back_and_is_asked_what_an_encoder_step_is(self):
        # A step on the way that read pictures of the render IS the encoder, though it read a film too: it is
        # planned with that film among its other files, and is not passed.
        title = carried((["out/title.png", WORK], [FILM]), made={"out/title.png": {"step": 0, "inputs": ["src/scene.c"]}})
        found = encode.plan(title, FILM, kinds)
        self.assertEqual((found["step"], found["pictures"], found["inputs"], "film" in found), (3, ["out/title.png"], [WORK], False))
        # The found step reads the film it writes; it is two commands; it failed: no encoder command.
        for name, change in (("reads its film", lambda one: one["reads"].append(WORK)),
                             ("two commands", lambda one: one["runs"].append(run(["./tag", WORK]))),
                             ("failed", lambda one: one["runs"][0].update(exit=1))):
            graph = carried(([WORK], [FILM]))
            change(graph["steps"][2])
            self.assertEqual(encode.plan(graph, FILM, kinds), {"why": "no_encoder_command"}, name)
        # ``kind`` is asked of what the steps on the way read that the render wrote, and of nothing else.
        asked = []
        encode.plan(carried(([WORK, "tools/publish.sh"], [FILM])), FILM, lambda path: asked.append(path) or kinds(path))
        self.assertEqual(sorted(asked), sorted([WORK, *FRAMES, SOUND]))


def gone(*paths):
    """``kinds`` of a tree in which the files ``paths`` are no files any more."""
    return lambda path: None if path in paths else kinds(path)


class ReasonTests(unittest.TestCase):
    """Why the step a film is followed back to is no encoder step: on graphs written here."""

    def test_pictures_the_render_removed_before_it_ended_are_said_to_be_removed(self):
        # The encoder read the pictures and the render then removed them: they are no pictures of the tree any more
        # (``kind``), and the graph says that they were removed. Not "no pictures": there were.
        for graph in ({**encode_tests.drawn(), "removed": FRAMES}, carried(([WORK], [FILM]), removed=[*FRAMES, WORK]),
                      {**encode_tests.drawn(), "removed": [*FRAMES, SOUND]}):
            self.assertEqual(encode.plan(graph, FILM, gone(*graph["removed"])), {"why": "pictures_removed"})
            # (a graph that does not say that they were removed says what such a render was told before)
            self.assertEqual(encode.plan({**graph, "removed": []}, FILM, gone(*graph["removed"])), {"why": "no_pictures"})
        # The film's own old name is gone as well where it was moved: that is the carrying, and no reason.
        self.assertEqual(encode.plan(carried(([WORK], [FILM]), removed=[WORK]), FILM, gone(WORK)), PLAN)
        # Files that are gone and that the step did not read say nothing of it.
        self.assertEqual(encode.plan({**encode_tests.drawn(), "removed": ["out/notes.txt"]}, FILM, lambda path: None),
                         {"why": "no_pictures"})
        # Nor do files it read that are gone and were kept (what they were is known), where they are no pictures:
        # two clips that were encoded from no picture file, joined and removed.
        clips = written(step(0, ["src/a.c"], ["out/a.mp4"]), step(1, ["src/b.c"], ["out/b.mp4"]),
                        step(2, ["out/a.mp4", "out/b.mp4"], [FILM]), removed=["out/a.mp4", "out/b.mp4"])
        self.assertEqual(encode.plan(clips, FILM, kinds), {"why": "no_pictures"})
        self.assertEqual(encode.plan(clips, FILM, gone("out/a.mp4", "out/b.mp4")), {"why": "pictures_removed"})
        # ... and a list that is gone and was kept is a file that is there and is no media (OTHER): no picture, and
        # no film that was carried.
        other = lambda path: encode.OTHER if path == "out/list.txt" else kinds(path)  # noqa: E731
        listed = written(step(0, ["src/a.c"], ["out/list.txt"]), step(1, ["out/list.txt"], [FILM]), removed=["out/list.txt"])
        self.assertEqual(encode.plan(listed, FILM, other), {"why": "no_pictures"})
        # (Not kept, nothing says what it was: it is followed as a film that was moved on, to a step that read no picture.)
        self.assertEqual(encode.plan(listed, FILM, gone("out/list.txt")), {"why": "no_pictures"})

    def test_a_step_that_read_what_the_render_wrote_outside_the_tree_and_no_picture_inside_it_says_so(self):
        # The pictures are written outside the tree: no step wrote a picture of the tree, and the encoder's step
        # is the one that read a file outside it (the trace's own sentence of the step, product_trace.OUTSIDE).
        def outside(**more):
            return written(step(0, ["src/scene.c"], [], runs=[run(["./scene"])]),
                           step(1, ["tools/score.py"], [SOUND], runs=[run(["python3", "tools/score.py", SOUND])]),
                           step(2, [SOUND, TABLE], [FILM], **more))

        self.assertEqual(encode.plan(outside(replayable=False, why=product_trace.OUTSIDE), FILM, kinds), {"why": "pictures_outside"})
        # Without that sentence, and with another: frames that never were files.
        self.assertEqual(encode.plan(outside(), FILM, kinds), {"why": "no_pictures"})
        self.assertEqual(encode.plan(outside(replayable=False, why="A command of this step read words the launcher itself "
                                             "wrote into a pipe."), FILM, kinds), {"why": "no_pictures"})
        # A step that read pictures of the tree as well is held by those, and is then asked whether it can be run again.
        self.assertEqual(encode.plan(encode_tests.drawn(replayable=False, why=product_trace.OUTSIDE), FILM, kinds),
                         {"why": "no_encoder_command"})
        self.assertEqual(product_trace.OUTSIDE, "A command of this step read a file outside the tree that an earlier command wrote.")

    def test_a_film_that_a_step_joined_from_several_files_of_the_render_is_said_to_be_joined(self):
        # The pictures are encoded by one step and the sound is joined by the next; two clips are joined: the step
        # that wrote the film read no picture, and pictures lie behind what it read.
        for graph in (carried(([WORK, SOUND], [FILM])),
                      carried(([WORK, "out/b.mp4"], [FILM]), made={"out/b.mp4": {"step": 2, "inputs": FRAMES}}),
                      carried(([WORK, "out/list.txt"], [FILM]), made={"out/list.txt": {"step": None, "inputs": []}})):
            self.assertEqual(encode.plan(graph, FILM, kinds), {"why": "film_joined"})
        # Clips that were encoded from no picture file (the sample film: its frames are piped): no pictures, as before.
        clips = written(step(0, ["src/a.c"], ["out/a.mp4"]), step(1, ["src/b.c"], ["out/b.mp4"]),
                        step(2, ["out/a.mp4", "out/b.mp4", "out/list.txt"], [FILM]))
        self.assertEqual(encode.plan(clips, FILM, kinds), {"why": "no_pictures"})
        # ... also where a clip was made with a picture of the tree's own (a logo): the render wrote no picture.
        clips["steps"][0]["reads"].append("assets/logo.png")
        clips["made"]["out/a.mp4"]["inputs"].append("assets/logo.png")
        self.assertEqual(encode.plan(clips, FILM, kinds), {"why": "no_pictures"})
        # A joined film whose parts the render removed: joined where they were kept and what they were is known,
        # removed where it is not.
        joined = carried(([WORK, SOUND], [FILM]), removed=[*FRAMES, WORK, SOUND])
        self.assertEqual(encode.plan(joined, FILM, kinds), {"why": "film_joined"})
        self.assertEqual(encode.plan(joined, FILM, gone(*FRAMES, WORK, SOUND)), {"why": "pictures_removed"})

    def test_an_encoder_that_reads_a_file_the_render_made_from_its_pictures_is_not_held_by_them(self):
        stats = "out/work/stats-0.log"

        def passes(inputs, **made):
            """A first pass that wrote ``stats`` from ``inputs``, and the encoder, which reads it beside its pictures."""
            graph = encode_tests.drawn()
            graph["steps"][2]["reads"] = sorted([*graph["steps"][2]["reads"], stats])
            graph["steps"].insert(2, step(3, inputs, [stats], runs=[run(["./first-pass"])]))
            graph["made"].update({stats: {"step": 3, "inputs": list(inputs)}, **made})
            return graph

        # Two passes: the second reads the statistics the first wrote of the pictures. A candidate's pictures would be
        # encoded with the ORIGINAL's statistics, and its own film would be refused: such a job is held exactly.
        self.assertEqual(encode.plan(passes(FRAMES), FILM, kinds), {"why": "input_from_pictures"})
        self.assertEqual(encode.plan(passes(FRAMES[:1]), FILM, kinds), {"why": "input_from_pictures"})
        # ... through other files (x264 writes the statistics under another name and renames them).
        through = passes([stats + ".temp"], **{stats + ".temp": {"step": 3, "inputs": [*FRAMES, "tables/grade.cube"]}})
        self.assertEqual(encode.plan(through, FILM, kinds), {"why": "input_from_pictures"})
        # A file that was made from no picture of the plan is one of the step's other files, as before: a list that was
        # written from the directory's names, a file made from pictures the step does not read.
        for inputs in (["tools/list.py"], [SOUND], ["out/other/frame-0.png"]):
            found = encode.plan(passes(inputs, **{"out/other/frame-0.png": {"step": 0, "inputs": ["src/scene.c"]}}), FILM, kinds)
            self.assertEqual((found["pictures"], found["inputs"]), (FRAMES, sorted([SOUND, stats, TABLE])), inputs)
        # The files the step itself wrote and read are its own doing (a rerun writes them again): not asked.
        own = encode_tests.drawn()
        own["steps"][2]["started"] = ["out/helper.sh"]
        own["made"]["out/helper.sh"] = {"step": 2, "inputs": FRAMES}
        self.assertEqual(encode.plan(own, FILM, kinds)["inputs"], sorted(["out/helper.sh", SOUND, TABLE]))

    def test_every_reason_of_a_plan_has_its_words_in_every_place_that_says_reasons(self):
        for why in (*encode.WHYS, "film_changed"):
            self.assertIn(why, product_contract.WHYS)
            self.assertIn(why, job.NOT_VISUAL)
            self.assertEqual(job._why({"why": why}), why)  # a record that names it is read as it


class TraceTests(trace_tests.Logs):
    """What the graph of a trace says of a rename, a removal and a file outside the tree, and what the
    plan makes of it: logs written here in strace's form (no render)."""

    PICTURES = ["out/frames/frame-0.png", "out/frames/frame-1.png"]

    def scene(self, pictures=PICTURES):
        return [trace_tests.spawn(100, 101, "/usr/bin/scene", ["scene"]), trace_tests.opened(101, "src/scene.c"),
                [trace_tests.opened(101, name, trace_tests.WRITE, fd=4, real=name if name.startswith("/") else None)
                 for name in pictures], trace_tests.exited(101)]

    def encoder(self, film, pictures=PICTURES):
        return [trace_tests.spawn(100, 102, "/usr/bin/ffmpeg", ["ffmpeg", "-i", pictures[0], film]),
                [trace_tests.opened(102, name, real=name if name.startswith("/") else None) for name in pictures],
                trace_tests.opened(102, film, trace_tests.WRITE, fd=4), trace_tests.exited(102)]

    def moved(self, pid, old, new):
        return [trace_tests.spawn(100, pid, "/usr/bin/mv", ["mv", old, new]), '%d rename("%s", "%s") = 0' % (pid, old, new),
                trace_tests.exited(pid)]

    def test_a_film_that_two_commands_renamed_is_followed_to_the_step_that_encoded_it(self):
        work, done, film = "out/work/film.mp4", "out/work/done.mp4", "out/film.mp4"
        found = self.graph(trace_tests.LAUNCH, self.scene(), self.encoder(work), self.moved(103, work, done),
                           self.moved(104, done, film), trace_tests.exited(100))
        # The entry of the name between does not say what it was renamed from; ``renamed`` says it of both.
        self.assertEqual((found["made"][done]["inputs"], found["made"][film]["inputs"]), ([], [done]))
        self.assertEqual(found["renamed"], {done: work, film: done})
        plan = encode.plan(found, film, kinds)
        self.assertEqual((plan.get("step"), plan.get("film"), plan.get("pictures")),
                         (self.step(found, "ffmpeg")["id"], work, self.PICTURES), plan)
        # One rename, by a command and by the launcher itself: the same walk.
        once = self.graph(trace_tests.LAUNCH, self.scene(), self.encoder(work), self.moved(103, work, film), trace_tests.exited(100))
        own = self.graph(trace_tests.LAUNCH, self.scene(), self.encoder(work), '100 rename("%s", "%s") = 0' % (work, film),
                         trace_tests.exited(100))
        self.assertEqual([one["id"] for one in own["steps"] if film in one["writes"]], [])
        for graph in (once, own):
            self.assertEqual(encode.plan(graph, film, kinds), plan)

    def test_pictures_that_a_command_removed_and_pictures_outside_the_tree_are_said_as_they_are(self):
        film = "out/film.mp4"
        removal = [trace_tests.spawn(100, 103, "/usr/bin/rm", ["rm", *self.PICTURES]),
                   ['103 unlinkat(AT_FDCWD</work/film>, "%s", 0) = 0' % name for name in self.PICTURES], trace_tests.exited(103)]
        found = self.graph(trace_tests.LAUNCH, self.scene(), self.encoder(film), removal, trace_tests.exited(100))
        self.assertEqual(found["removed"], self.PICTURES)
        self.assertEqual(encode.plan(found, film, gone(*self.PICTURES)), {"why": "pictures_removed"})
        # ... with the film moved into place after it was encoded (the shape of issue 117).
        work = "out/work/film.mp4"
        found = self.graph(trace_tests.LAUNCH, self.scene(), self.encoder(work), self.moved(104, work, film), removal,
                           trace_tests.exited(100))
        self.assertEqual(encode.plan(found, film, gone(*self.PICTURES, work)), {"why": "pictures_removed"})
        # Pictures that are written and read outside the tree: the graph names none, and says of the encoder's step
        # that it read a file outside the tree that an earlier command wrote. The sound, which it read in the tree
        # and another step wrote, is no film that was carried: the encoder's step is the one that is asked.
        away = ["/tmp/frames/frame-0.png", "/tmp/frames/frame-1.png"]
        score = [trace_tests.spawn(100, 105, "/usr/bin/score", ["score"]), trace_tests.opened(105, "out/score.wav", trace_tests.WRITE),
                 trace_tests.exited(105)]
        found = self.graph(trace_tests.LAUNCH, self.scene(away), score, self.encoder(film, [*away, "out/score.wav"]),
                           trace_tests.exited(100))
        self.assertEqual(self.step(found, "ffmpeg").get("why"), product_trace.OUTSIDE)
        self.assertEqual(encode.plan(found, film, kinds), {"why": "pictures_outside"})


class StageTests(unittest.TestCase):
    """Where the step's film is read: on a tree and a block written here, no render, no encoder."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.tree = Path(self.temporary.name).resolve() / "tree"
        (self.tree / "out").mkdir(parents=True)
        (self.tree / FILM).write_bytes(b"the film of the render")
        self.stage = self.tree.parent / "stage"
        render_tests.unconfined_where_no_sandbox(self)
        self.block = {"kind": "video", "build": [], "env": {},
                      "commands": [{"id": "film", "tier": "full", "argv": ["./render.sh"], "outputs": [FILM], "cpus": 1,
                                    "gpus": 0, "timeout": 90}]}

    def again(self, line, **more):
        plan = {"step": 2, "cwd": ".", "runs": [{key: value for key, value in run(["sh", "-c", line], program="/bin/sh").items()
                                                  if key != "after"}],
                "channels": [], "pictures": FRAMES, "inputs": [], **more}
        try:
            return encode.again(self.tree, self.block, self.block["commands"][0], plan, FILM, stage=self.stage,
                                deadline=time.monotonic() + 120, tools=None)
        finally:
            self.assertFalse(self.stage.exists())

    def test_the_step_s_film_is_read_where_the_plan_says_the_step_wrote_it(self):
        # The stage is given the directory the step writes its film in, and what the step leaves THERE is read.
        found = self.again("test -d out/work && echo given; echo no film > %s" % WORK, film=WORK)
        self.assertEqual((found["status"], found["why"], found["output_tail"]["stdout"]), ("output_missing", "not_decodable", "given\n"))
        # What it writes at the declared place is not the step's film: the render carried it there, the step does not.
        found = self.again("mkdir -p out; echo no film > %s" % FILM, film=WORK)
        self.assertEqual((found["status"], found["why"]), ("output_missing", "not_made"))
        self.assertEqual((self.tree / FILM).read_bytes(), b"the film of the render")  # the tree is as it was
        self.assertFalse((self.tree / "out" / "work").exists())

    def test_a_plan_that_names_no_film_is_read_at_the_declared_place_as_before(self):
        for more in ({}, {"film": None}):
            found = self.again("test -d out/work || echo none; echo no film > %s" % FILM, **more)
            self.assertEqual((found["status"], found["why"], found["output_tail"]["stdout"]),
                             ("output_missing", "not_decodable", "none\n"), more)
            found = self.again("mkdir -p out/work; echo no film > %s" % WORK, **more)
            self.assertEqual((found["status"], found["why"]), ("output_missing", "not_made"), more)

    def test_a_film_whose_path_leads_out_of_the_tree_starts_nothing(self):
        for film in ("../film.mp4", "/tmp/film.mp4", "out/../../film.mp4", ".."):
            found = self.again("echo started; exit 3", film=film)
            self.assertEqual((found["status"], found.get("why"), "output_tail" in found), ("failed", "directory", False), film)


# What the pictures project's render.sh has in the place of its encoder's line, by the shape of the render.
PLACE = '"out/film-$W.mp4"'
TEMP = "mkdir -p out/work\n" + pictures.ENCODE.replace(PLACE, WORK)
WRAP = '"$FFMPEG" -nostdin -v error -y -i %s -c copy '
PASSES = ("-sws_flags accurate_rnd+bitexact -c:v libx264 -preset medium -threads 1 -b:v 200k -pix_fmt yuv420p "
          "-x264-params keyint=24:bframes=2")
SHAPES = {
    "moved": TEMP + "mv -f " + WORK + " " + PLACE + "\n",
    "copied": TEMP + "cp " + WORK + " " + PLACE + "\n",
    "wrapped": TEMP + WRAP % WORK + "-movflags +faststart " + PLACE + "\n",
    "launcher": TEMP,  # ... and the declared command is a driver that starts render.sh and renames the film itself
    "encoded_again": TEMP + '"$FFMPEG" -nostdin -v error -y -i ' + WORK + " -vf negate $ENC -c:a copy " + PLACE + "\n",
    "another_container": TEMP.replace(WORK, "out/work/film.mkv") + WRAP % "out/work/film.mkv" + PLACE + "\n",
    # The pictures are encoded without the sound, which a second command joins.
    "sound_joined": 'mkdir -p out/work\n"$FFMPEG" -nostdin -v error -y -framerate 24 -i "out/frames/frame-%d.png" $ENC '
                    'out/work/video.mp4\n"$FFMPEG" -nostdin -v error -y -i out/work/video.mp4 -i out/score.wav -c:v copy '
                    "-c:a aac -b:a 128k -shortest " + PLACE + "\n",
    # Two passes: the second reads the statistics that the first wrote of the pictures.
    "two_passes": 'mkdir -p out/work\n"$FFMPEG" -nostdin -v error -y -framerate 24 -i "out/frames/frame-%d.png" ' + PASSES
                  + ' -pass 1 -passlogfile out/work/stats -an -f null /dev/null\n"$FFMPEG" -nostdin -v error -y -framerate 24 '
                  '-i "out/frames/frame-%d.png" -i out/score.wav ' + PASSES + " -pass 2 -passlogfile out/work/stats -c:a aac "
                  "-b:a 128k -shortest " + PLACE + "\n",
    # The pictures are removed when the film is encoded; and the film is moved into place as well (issue 117).
    "removed": pictures.ENCODE + "rm -rf out/frames\n",
    "moved_removed": TEMP + "mv -f " + WORK + " " + PLACE + "\nrm -rf out/frames out/work\n",
}
DRIVER = ("import os, subprocess\n"
          "subprocess.run(['sh', './render.sh'], check=True)\n"
          "os.replace(%r, %r)\n" % (WORK, FILM))
assert pictures.ENCODE.count(PLACE) == 1
NUMBER = itertools.count(1)  # a branch and a keep directory of its own for every commit and every freeze


@unittest.skipIf(MISSING, MISSING)
class Carried(render_tests.Rendering):
    """The pictures project in each shape, a commit of its own: frozen as a job's first render is, and compared."""

    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.top = Path(cls.temporary.name).resolve()
        cls.root = cls.top / "repository"
        pictures.project(cls.root)
        cls.head = pictures.head(cls.root)
        cls.script = (cls.root / "render.sh").read_text(encoding="utf-8")
        assert cls.script.count(pictures.ENCODE) == 1
        render_tests.unconfined_where_no_sandbox(cls)

    def batch(self, commit, shape, **more):
        block = pictures.block(**({"argv": ["python3", "drive.py"]} if shape == "launcher" else {}))
        answer = runs.product(self.root, block, [{"name": "only", "commit": commit, "commands": ["film"], **more}], budget=600)
        self.assertIsNone(answer["reason"], answer)
        return answer["renders"]["only"]

    def frozen(self, shape):
        """The original in the shape ``shape``, rendered as a freeze's first render: (its commit, the
        render's answer, where it kept its files)."""
        files = {"render.sh": self.script.replace(pictures.ENCODE, SHAPES[shape]),
                 **({"drive.py": DRIVER} if shape == "launcher" else {})}
        commit, kept = self.commit("%s-%d" % (shape, next(NUMBER)), files), self.top / ("kept-%s-%d" % (shape, next(NUMBER)))
        render = self.batch(commit, shape, trace=True, keep=str(kept), visual=True)
        record = render["commands"]["film"]
        self.assertEqual(record["status"], "rendered", record)
        if record.get("trace") != "strace":
            self.skipTest("no trace where this test runs: " + str(product_trace.usable()[1]))
        return commit, render, kept

    def compared(self, shape, commit, render, kept):
        """The record of a candidate's render of ``commit``, held against the frozen render of the shape."""
        record, visual = render["commands"]["film"], render["commands"]["film"]["visual"][FILM]
        against = {"film": {FILM: {
            "digests": [record["outputs"][FILM]["digest"]], "media": [str(kept / "film" / FILM)],
            "sha256": [record["files"][FILM]["sha256"]], "envelope": None,
            "visual": {"plan": visual["plan"], "inputs": visual["inputs"],
                       "packs": [str(kept / "film" / product_visual.kept_name(FILM))],
                       "copies": encode.copies(kept / "film" / encode.kept(FILM), visual["plan"]), "modes": visual["modes"],
                       "sha256": [visual["pack"]["sha256"]], **{key: visual["pack"][key] for key in runs.FACTS},
                       "limits": product_visual.limits(), "evidence": None}}}}
        found = self.batch(commit, shape, original=render["tree"], against=against)["commands"]["film"]
        self.assertEqual(found["status"], "rendered", found)
        return found

    def test_a_film_that_is_carried_into_place_as_it_was_encoded_is_held_by_its_pictures(self):
        for shape in ("moved", "copied", "wrapped", "launcher"):
            with self.subTest(shape=shape):
                commit, render, kept = self.frozen(shape)
                record = render["commands"]["film"]
                visual = record["visual"][FILM]
                # Planned: the step that read the pictures, which wrote the film at another name than the declared.
                self.assertEqual(sorted(visual), ["inputs", "modes", "own", "pack", "plan", "repeatable"], visual)
                plan = visual["plan"]
                self.assertEqual((plan["film"], plan["pictures"], plan["inputs"]), (WORK, pictures.PICTURES, [SOUND]))
                self.assertEqual((plan["runs"][0]["argv"][-1], Path(plan["runs"][0]["program"]).name), (WORK, "ffmpeg"))
                wrote = [step["id"] for step in record["graph"]["steps"] if FILM in step["writes"]]
                self.assertEqual(wrote == [], shape == "launcher")  # the launcher's own rename is no step's
                self.assertNotIn(plan["step"], wrote)
                # Proved: the step, run again on the render's pictures, wrote the film that stands in the declared place.
                self.assertIs(visual["repeatable"], True)
                self.assertTrue((kept / "film" / product_visual.kept_name(FILM)).is_file())
                # A candidate that changed a scene within the bounds: measured, and its film is the original step's
                # film of its own pictures.
                changed = self.compared(shape, self.commit("changed-%d" % next(NUMBER), pictures.files("changed"), base=commit), render, kept)
                self.assertNotEqual(changed["outputs"][FILM]["digest"], record["outputs"][FILM]["digest"])
                verdict = changed["judged"][FILM]["visual"]
                self.assertEqual((verdict["within"], verdict["film"], verdict["missing"]), (True, {"held": True, "why": None}, []), verdict)
                self.assertGreater(verdict["figures"]["mean_pixel"]["reading"], 0)
                # One that left the pictures as they are and encodes them worse: its pictures are within every
                # bound, and its film is not the film the original's step writes of them.
                script = self.script.replace(pictures.ENCODE, SHAPES[shape])
                self.assertEqual(script.count("-crf 15 "), 1)
                worse = self.compared(shape, self.commit("worse-%d" % next(NUMBER), {"render.sh": script.replace("-crf 15 ", "-crf 30 ")},
                                                         base=commit), render, kept)
                verdict = worse["judged"][FILM]["visual"]
                self.assertEqual((verdict["within"], verdict["film"]["held"], verdict["film"]["why"]),
                                 (False, False, "re_encode_differs"), verdict)
                self.assertEqual(verdict["figures"]["mean_pixel"]["reading"], 0)

    def test_a_candidate_that_changes_the_film_after_it_was_encoded_is_refused(self):
        # The original moves the film; the candidate encodes it again on the way, with a filter. Its pictures are
        # the original's, and what stands in the declared place is not what the original's step writes of them.
        commit, render, kept = self.frozen("moved")
        files = {"render.sh": self.script.replace(pictures.ENCODE, SHAPES["encoded_again"])}
        found = self.compared("moved", self.commit("changed-%d" % next(NUMBER), files, base=commit), render, kept)
        verdict = found["judged"][FILM]["visual"]
        self.assertEqual((verdict["within"], verdict["film"]["held"], verdict["film"]["why"]), (False, False, "re_encode_differs"), verdict)

    def test_a_film_that_was_changed_after_it_was_encoded_is_not_held_by_its_pictures(self):
        # A second encoding with a filter; a wrapping into another container (another time base, other facts of
        # the streams): the step is found, and its film is not the one in the declared place. Nothing is kept.
        for shape in ("encoded_again", "another_container"):
            with self.subTest(shape=shape):
                commit, render, kept = self.frozen(shape)
                visual = render["commands"]["film"]["visual"][FILM]
                self.assertEqual((sorted(visual), visual["encoder"]["status"]), (["encoder", "why"], "encoded"), visual)
                self.assertNotEqual(visual["encoder"]["digest"], render["commands"]["film"]["outputs"][FILM]["digest"])
                self.assertFalse((kept / "film" / product_visual.kept_name(FILM)).exists())
                self.assertFalse((kept / "film" / encode.kept(FILM)).exists())
                # The reason is its own: the step repeats (it wrote one film both times), and what carried the film
                # changed it. Not "the encoder does not repeat".
                self.assertEqual(visual["why"], "film_changed")
                self.assertTrue(job._spoken(visual).startswith("the step that read the pictures, run again, wrote the same film "
                                                               "each time, which is not the film at the declared place"))

    def test_a_carried_film_whose_step_does_not_repeat_is_not_said_to_be_changed(self):
        # A film that was carried and whose step, run again, does not write the render's film: the step is run on,
        # ENCODES times in all, to see whether it repeats. One other film every time: the film was changed after it
        # was encoded. Anything else is an encoder that does not repeat, as of a film that was not carried.
        real, calls = encode.again, []

        def again(*arguments, **more):
            said = real(*arguments, **more)
            calls.append(said["fingerprint"]["digest"])
            other = others.get(len(calls))
            return said if other is None else {"status": "failed", "exit_code": 1} if other == "failed" else \
                {**said, "fingerprint": {**said["fingerprint"], "digest": other * 64}}

        for others, started, why in (({1: "0", 2: "0"}, 2, "film_changed"), ({1: "0", 2: "1"}, 2, "encoder_not_repeatable"),
                                     ({1: "0"}, 2, "encoder_not_repeatable"), ({2: "0"}, 2, "encoder_not_repeatable"),
                                     ({1: "failed"}, 1, "encoder_not_repeatable"), ({1: "0", 2: "failed"}, 2, "encoder_not_repeatable"),
                                     ({}, 2, None)):
            calls.clear()
            with self.subTest(others=others), patch.object(encode, "again", side_effect=again):
                visual = self.frozen("moved")[1]["commands"]["film"]["visual"][FILM]
                self.assertEqual((len(calls), visual.get("why"), visual.get("repeatable")), (started, why, None if why else True))
        self.assertEqual(runs.ENCODES, 2)

    def test_a_render_that_is_not_held_by_its_pictures_says_the_reason_that_is_true(self):
        for shape, why in (("sound_joined", "film_joined"), ("two_passes", "input_from_pictures")):
            with self.subTest(shape=shape):
                commit, render, kept = self.frozen(shape)
                self.assertEqual(render["commands"]["film"]["visual"], {FILM: {"why": why}})
                self.assertFalse((kept / "film" / product_visual.kept_name(FILM)).exists())
        # Pictures the render removed before it ended (the shape of issue 117, also with the film moved into place):
        # what the command wrote was kept while it ran (product_keep), the film is held by them, and the plan says
        # that they were kept. On a machine that cannot keep them the render says that they were removed, with why.
        for shape in ("removed", "moved_removed"):
            with self.subTest(shape=shape):
                commit, render, kept = self.frozen(shape)
                visual = render["commands"]["film"]["visual"][FILM]
                self.assertEqual((visual.get("repeatable"), (visual.get("plan") or {}).get("kept")), (True, True), visual)
                self.assertTrue((kept / "film" / product_visual.kept_name(FILM)).is_file())
            with self.subTest(shape=shape, keeper="none"), \
                    patch.object(product_keep, "_system", side_effect=OSError(errno.ENOSYS, "this system has no inotify: none")):
                commit, render, kept = self.frozen(shape)
                visual = render["commands"]["film"]["visual"][FILM]
                self.assertEqual((visual.get("why"), "no inotify" in visual.get("said", "")), ("pictures_removed", True), visual)
                self.assertFalse((kept / "film" / product_visual.kept_name(FILM)).exists())
        # What a plan says beside its reason stays in the render's record: what the trace did not follow, which the
        # owner's sentence then names (job_tools.product._spoken).
        untraced = {"why": "no_trace", "unseen": ["mount"]}
        with patch.object(encode, "plan", return_value=dict(untraced)):
            visual = self.frozen("moved")[1]["commands"]["film"]["visual"]
        self.assertEqual(visual, {FILM: untraced})
        self.assertIn("it mounted a file system", job._spoken(visual[FILM]))


if __name__ == "__main__":
    unittest.main()
