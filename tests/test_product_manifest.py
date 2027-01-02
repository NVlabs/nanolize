# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The generated manifest of a product job (nanolize.product_manifest): the cut into units, the
split of the need set into text, carried files and links, the manifest a plan accepts, and
files with the same bytes. The graph is the sample's recorded trace; the tree is a copy of the
sample project."""
from __future__ import annotations

import copy
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from nanolize import product_manifest, product_trace
from nanolize.capabilities import plan_capabilities

import product_sample

ROOT = "/work/film"
SAMPLE = Path(__file__).with_name("product_trace_sample.strace")
USED = sorted(product_sample.USED)
WIDE = sorted(USED + ["tools/preview.py"])  # the render lists tools/: the script's sibling is in the wide need set
OUTSIDE = sorted(set(product_sample.UNUSED) - {"tools/preview.py"})


def sample():
    return product_trace.graph(SAMPLE, ROOT)


def by_id(units):
    return {unit["id"]: unit for unit in units}


def part(reads=(), programs=(), script=None, made=(), starts=(), lists=(), run=0):
    """Who read what in a step, as a graph says it (product_trace.graph, "parts")."""
    return {"run": run, "programs": sorted(programs), "script": script, "reads": sorted(reads),
            "lists": sorted(lists), "starts": sorted(starts), "made": sorted(made)}


def step(number, argv, reads=(), started=(), probed=(), cwd=".", parts=None):
    """A step; ``parts``: who read what (without it one command that is no program read all of it)."""
    found = {"id": number, "commands": [list(argv)], "cwd": cwd, "reads": sorted(reads), "writes": [], "after": [],
             "started": sorted(started), "probed": sorted(probed), "lists": [], "links": [],
             "parts": [part(set(reads) | set(probed))] if parts is None else parts,
             "runs": [{"argv": list(argv), "program": "", "cwd": cwd, "env": {"set": {}, "unset": []}, "stdin": None,
                       "stdout": None, "stderr": None, "after": [], "exit": 0}], "channels": [], "replayable": True}
    found["lists"] = sorted({name for one in found["parts"] for name in one["lists"]})
    return found


def graph_of(steps, made, launcher=("render.sh",)):
    return {"schema": 1, "launcher": {"commands": [["./render.sh"]], "cwd": ".", "reads": sorted(launcher), "writes": [],
                                      "probed": [], "started": [], "lists": [], "links": []},
            "steps": steps, "read": [], "probed": [], "written": sorted(made), "removed": [], "lists": [], "links": [],
            "made": made, "processes": len(steps), "environment": True}


class UnitTests(unittest.TestCase):
    def test_the_sample_is_cut_by_its_programs_with_the_shared_header_a_unit_of_its_own(self):
        units = product_manifest.units(sample(), USED, {name: 10 * (at + 1) for at, name in enumerate(USED)})
        self.assertEqual([unit["id"] for unit in units],
                         ["shared-1", "unit-scene_a", "unit-scene_b", "unit-score", "driver"])
        found = by_id(units)
        self.assertEqual(found["shared-1"], {"id": "shared-1", "label": "shared by 2 programs", "files": ["src/common.h"],
                                             "depends_on": [], "programs": ["build/scene_a", "build/scene_b"],
                                             "replay": [4, 5], "tokens": 20})
        self.assertEqual(found["unit-scene_a"], {"id": "unit-scene_a", "label": "build/scene_a", "files": ["src/scene_a.c"],
                                                 "depends_on": ["shared-1"], "programs": ["build/scene_a"],
                                                 "replay": [4], "tokens": 30})
        self.assertEqual((found["unit-scene_b"]["files"], found["unit-scene_b"]["replay"]), (["src/scene_b.c"], [5]))
        self.assertEqual(found["unit-score"], {"id": "unit-score", "label": "tools/score.py", "files": ["tools/score.py"],
                                               "depends_on": [], "programs": ["tools/score.py"], "replay": [6],
                                               "tokens": 50})
        self.assertEqual(found["driver"], {"id": "driver", "label": "launcher and build files", "files": ["render.sh"],
                                           "depends_on": [], "programs": [], "replay": [], "tokens": 10})

    def test_the_units_cover_the_wide_need_set_and_say_which_files_only_it_holds(self):
        units = product_manifest.units(sample(), WIDE, {name: 5 for name in WIDE}, set(USED))
        found = by_id(units)
        self.assertEqual(sorted(name for unit in units for name in unit["files"]), WIDE)
        # The sibling is the unit's whose program listed its directory.
        self.assertEqual((found["unit-score"]["files"], found["unit-score"]["wide"], found["unit-score"]["tokens"]),
                         (["tools/preview.py", "tools/score.py"], ["tools/preview.py"], 10))
        # Both counts: the whole unit's, and of them what only the wide rung holds.
        self.assertEqual([(unit["id"], unit["tokens"], unit["wide_tokens"]) for unit in units],
                         [("shared-1", 5, 0), ("unit-scene_a", 5, 0), ("unit-scene_b", 5, 0), ("unit-score", 10, 5),
                          ("driver", 5, 0)])
        self.assertNotIn("wide_tokens", product_manifest.units(sample(), WIDE, None, set(USED))[0])
        self.assertEqual([unit["wide"] for unit in units if unit["id"] != "unit-score"], [[], [], [], []])
        self.assertNotIn("wide", product_manifest.units(sample(), WIDE)[0])
        self.assertEqual([unit["wide"] for unit in product_manifest.units(None, WIDE, None, set(USED))],
                         [[], ["tools/preview.py"], []])

    def test_every_file_of_the_need_set_is_in_exactly_one_unit_and_no_other_file_is_in_any(self):
        need = USED + ["docs/never-read.md"]  # a file the graph does not know goes to the driver
        units = product_manifest.units(sample(), need)
        owned = [name for unit in units for name in unit["files"]]
        self.assertEqual(sorted(owned), sorted(need))
        self.assertIn("docs/never-read.md", by_id(units)["driver"]["files"])
        self.assertNotIn("tokens", units[0])
        self.assertEqual(product_manifest.units(sample(), []), [])

    def test_what_a_built_program_reads_while_it_runs_is_that_programs(self):
        made = {"build/scene": {"step": 0, "inputs": ["src/scene.c"]}}
        ran = part(["build/scene", "shots/a.cfg", "shots/lut.cube"], programs=["build/scene"])
        graph = graph_of([step(0, ["cc", "src/scene.c"], ["src/scene.c"]),
                          step(1, ["./build/scene", "shots/a.cfg"], ["build/scene", "shots/a.cfg"], ["build/scene"],
                               probed=["shots/lut.cube"], parts=[ran])], made)
        units = by_id(product_manifest.units(graph, ["render.sh", "shots/a.cfg", "shots/lut.cube", "src/scene.c"]))
        self.assertEqual(sorted(units), ["driver", "unit-scene"])
        self.assertEqual(units["unit-scene"]["files"], ["shots/a.cfg", "shots/lut.cube", "src/scene.c"])
        self.assertEqual(units["unit-scene"]["replay"], [1])

    def test_a_script_is_a_program_where_its_command_wrote_of_the_film_and_started_nothing_of_the_tree(self):
        need = ["CMakeLists.txt", "check.py", "notes.txt", "render.sh", "src/unbuilt.c", "tables.in", "tools/gen.sh",
                "tools/mix.py", "words.txt"]
        graph = graph_of([
            # a script the kernel ran, and one an interpreter was given: each wrote a file of the film
            step(0, ["./tools/gen.sh", "tables.in"], ["tables.in", "tools/gen.sh"], ["tools/gen.sh"],
                 parts=[part(["tables.in", "tools/gen.sh"], programs=["tools/gen.sh"], made=["out/tables.bin"])]),
            step(1, ["python3", "-B", "tools/mix.py", "notes.txt"], ["notes.txt", "tools/mix.py"],
                 parts=[part(["notes.txt", "tools/mix.py"], script="tools/mix.py", made=["out/mix.wav"])]),
            # a command that is no program and was given no script; a script that wrote nothing (it only checks);
            # a script that is no file a unit can own (the need set given does not hold it)
            step(2, ["cmake", "-S", "."], ["CMakeLists.txt"], probed=["src/unbuilt.c"]),
            step(3, ["python3", "check.py"], ["check.py"], parts=[part(["check.py"], script="check.py")]),
            step(4, ["python3", "tools/pack.pyz"], ["tools/pack.pyz", "words.txt"],
                 parts=[part(["tools/pack.pyz", "words.txt"], script="tools/pack.pyz", made=["out/pack.bin"])])],
            {"out/tables.bin": {"step": 0, "inputs": ["tables.in", "tools/gen.sh"]},
             "out/mix.wav": {"step": 1, "inputs": ["notes.txt", "tools/mix.py"]}})
        units = by_id(product_manifest.units(graph, need))
        self.assertEqual(units["unit-gen"]["files"], ["tables.in", "tools/gen.sh"])
        self.assertEqual((units["unit-gen"]["programs"], units["unit-gen"]["replay"]), (["tools/gen.sh"], [0]))
        self.assertEqual((units["unit-mix"]["files"], units["unit-mix"]["replay"]), (["notes.txt", "tools/mix.py"], [1]))
        self.assertEqual(units["driver"]["files"], ["CMakeLists.txt", "check.py", "render.sh", "src/unbuilt.c", "words.txt"])
        self.assertEqual(sorted(units), ["driver", "unit-gen", "unit-mix"])

    def test_a_file_the_launcher_and_a_program_both_read_is_shared_and_both_depend_on_it(self):
        mix = part(["settings.env", "tools/mix.py"], script="tools/mix.py", made=["out/mix.wav"])
        graph = graph_of([step(0, ["python3", "tools/mix.py"], ["settings.env", "tools/mix.py"], parts=[mix])],
                         {"out/mix.wav": {"step": 0, "inputs": ["settings.env", "tools/mix.py"]}},
                         launcher=("render.sh", "settings.env"))
        units = by_id(product_manifest.units(graph, ["render.sh", "settings.env", "tools/mix.py"]))
        self.assertEqual(units["shared-1"]["files"], ["settings.env"])
        self.assertEqual((units["shared-1"]["label"], units["shared-1"]["programs"]),
                         ("shared with the launcher", ["tools/mix.py"]))
        self.assertEqual((units["unit-mix"]["depends_on"], units["driver"]["depends_on"]), (["shared-1"], ["shared-1"]))

    def test_what_builds_and_what_launches_is_the_drivers_whatever_the_steps_first_word_names(self):
        # Review trace2, finding 5. One build step of several commands: a compiler's wrapper that an interpreter
        # was given, another program's build script, a header only a failed compile read. A render step whose
        # script starts the built program, which reads its own table; a helper the program started reads its list.
        made = {"bin/a": {"step": 0, "inputs": ["bin/a.o"]}, "bin/a.o": {"step": 0, "inputs": ["a/main.c"]},
                "out/a.raw": {"step": 1, "inputs": ["bin/a", "a/table.cfg"]}}
        build = step(0, ["sh", "tools/cxx.sh", "a/main.c"],
                     ["a/build.sh", "a/main.c", "b/build.sh", "opt/fast.h", "tools/cxx.sh"],
                     parts=[part(["a/main.c", "tools/cxx.sh"], script="tools/cxx.sh", made=["bin/a.o"]),
                            part(["a/build.sh", "b/build.sh"], run=1, made=["bin/a"]),
                            part(["opt/fast.h"], run=2)])
        render = step(1, ["python3", "blocks.py", "48"], ["a/table.cfg", "a/list.txt", "bin/a", "blocks.py", "cut.json"],
                      ["bin/a"], probed=["a/lut.cube"],
                      parts=[part(["blocks.py", "cut.json"], script="blocks.py", starts=["bin/a"], made=["out/blocks.log"]),
                             part(["a/list.txt", "a/lut.cube", "a/table.cfg", "bin/a"], programs=["bin/a"],
                                  made=["out/a.raw"])])
        need = ["a/build.sh", "a/list.txt", "a/lut.cube", "a/main.c", "a/table.cfg", "b/build.sh", "blocks.py", "cut.json",
                "opt/fast.h", "render.sh", "tools/cxx.sh"]
        units = by_id(product_manifest.units(graph_of([build, render], made), need))
        self.assertEqual(sorted(units), ["driver", "unit-a"])
        self.assertEqual(units["unit-a"]["files"], ["a/list.txt", "a/lut.cube", "a/main.c", "a/table.cfg"])
        self.assertEqual(units["driver"]["files"], ["a/build.sh", "b/build.sh", "blocks.py", "cut.json", "opt/fast.h",
                                                    "render.sh", "tools/cxx.sh"])
        self.assertEqual((units["unit-a"]["replay"], units["driver"]["replay"]), ([1], []))

    def test_a_file_is_the_scripts_whose_own_command_read_it_not_the_first_script_of_its_step(self):
        # One step of two commands a pipe joins, each an interpreter with its script; a third command of the
        # step was given a module's name, so what it read has no script to be of.
        made = {"out/film.raw": {"step": 0, "inputs": ["draw.py", "mix.py", "shapes.txt", "levels.txt"]}}
        joined = step(0, ["python3", "draw.py"], ["draw.py", "levels.txt", "mix.py", "pkg/main.py", "shapes.txt"], parts=[
            part(["draw.py", "shapes.txt"], script="draw.py", made=["out/film.raw"]),
            part(["levels.txt", "mix.py"], script="mix.py", made=["out/film.raw"], run=1),
            part(["pkg/main.py", "shapes.txt"], made=["out/film.raw"], run=2)])
        need = ["draw.py", "levels.txt", "mix.py", "pkg/main.py", "render.sh", "shapes.txt"]
        units = by_id(product_manifest.units(graph_of([joined], made), need))
        self.assertEqual({name: unit["files"] for name, unit in units.items()},
                         {"unit-draw": ["draw.py"], "unit-mix": ["levels.txt", "mix.py"], "shared-1": ["shapes.txt"],
                          "driver": ["pkg/main.py", "render.sh"]})
        # What a command without a script read is the driver's too: the script and the driver share the file.
        self.assertEqual((units["shared-1"]["label"], units["shared-1"]["programs"], units["unit-draw"]["depends_on"],
                          units["driver"]["depends_on"]), ("shared with the launcher", ["draw.py"], ["shared-1"], ["shared-1"]))

    def test_a_process_that_became_a_built_program_is_the_program_and_the_script_that_started_it_launches(self):
        made = {"bin/a": {"step": 0, "inputs": ["a/main.c"]}}
        # sh a/run.sh, whose last word is "exec ./bin/a": one process, first the script's shell, then the program.
        both = part(["a/run.sh", "a/table.cfg", "bin/a"], programs=["bin/a"], script="a/run.sh", made=["out/a.raw"])
        # a script the kernel ran that then became a script again: which of the two is the program is not known
        two = part(["b/one.sh", "b/two.sh", "b/words.txt"], programs=["b/one.sh", "b/two.sh"], made=["out/b.raw"])
        graph = graph_of([step(0, ["cc", "a/main.c"], ["a/main.c"]),
                          step(1, ["sh", "a/run.sh"], ["a/run.sh", "a/table.cfg", "bin/a"], ["bin/a"], parts=[both]),
                          step(2, ["./b/one.sh"], ["b/one.sh", "b/two.sh", "b/words.txt"], ["b/one.sh", "b/two.sh"],
                               parts=[two])], made)
        need = ["a/main.c", "a/run.sh", "a/table.cfg", "b/one.sh", "b/two.sh", "b/words.txt", "render.sh"]
        units = by_id(product_manifest.units(graph, need))
        self.assertEqual({name: unit["files"] for name, unit in units.items()},
                         {"unit-a": ["a/main.c", "a/table.cfg"],
                          "driver": ["a/run.sh", "b/one.sh", "b/two.sh", "b/words.txt", "render.sh"]})

    def test_a_listing_gives_a_file_to_a_program_only_where_nothing_read_the_file(self):
        mix = part(["tools/mix.py"], script="tools/mix.py", made=["out/mix.wav"], lists=[".", "tools"])
        graph = graph_of([step(0, ["python3", "tools/mix.py"], ["tools/mix.py"], parts=[mix]),
                          step(1, ["sh", "tools/pack.sh"], ["tools/pack.sh"], parts=[part(["tools/pack.sh"])])],
                         {"out/mix.wav": {"step": 0, "inputs": ["tools/mix.py"]}})
        need = [".gitignore", "docs/unlisted.md", "render.sh", "tools/mix.py", "tools/pack.sh", "tools/preview.py"]
        units = by_id(product_manifest.units(graph, need, None, {"render.sh", "tools/mix.py", "tools/pack.sh"}))
        # The script's interpreter listed the top and tools/: of the files there, those that nothing read are the
        # script's (the wide rung's); the launcher's own script and the packer another command read stay the driver's.
        self.assertEqual(units["unit-mix"]["files"], [".gitignore", "tools/mix.py", "tools/preview.py"])
        self.assertEqual(units["unit-mix"]["wide"], [".gitignore", "tools/preview.py"])
        self.assertEqual(units["driver"]["files"], ["docs/unlisted.md", "render.sh", "tools/pack.sh"])
        # A directory the launcher listed too: the file is shared with it.
        graph["launcher"]["lists"] = ["tools"]
        again = by_id(product_manifest.units(graph, need))
        self.assertEqual((again["shared-1"]["files"], again["unit-mix"]["files"]),
                         (["tools/preview.py"], [".gitignore", "tools/mix.py"]))

    def test_of_a_step_that_does_not_say_who_read_what_nothing_is_a_programs(self):
        made = {"bin/a": {"step": 0, "inputs": ["a/main.c"]}}
        render = step(1, ["python3", "blocks.py", "48"], ["a/table.cfg", "bin/a", "blocks.py"], ["bin/a"], probed=["a/lut.cube"])
        del render["parts"]
        graph = graph_of([step(0, ["cc", "a/main.c"], ["a/main.c"]), render], made)
        units = by_id(product_manifest.units(graph, ["a/lut.cube", "a/main.c", "a/table.cfg", "blocks.py", "render.sh"]))
        self.assertEqual({name: unit["files"] for name, unit in units.items()},
                         {"unit-a": ["a/main.c"], "driver": ["a/lut.cube", "a/table.cfg", "blocks.py", "render.sh"]})
        self.assertEqual(units["unit-a"]["replay"], [1])  # the step still starts the program

    def test_the_units_of_several_commands_are_cut_from_all_their_graphs_together(self):
        # Two declared commands, two films: each builds and runs its own program; both programs include all.h.
        def command(name, launcher, also=()):
            made = {"bin/" + name: {"step": 0, "inputs": [name + ".c", "all.h"]},
                    "out/%s.raw" % name: {"step": 1, "inputs": ["bin/" + name, name + ".cfg"]}}
            ran = part(["bin/" + name, name + ".cfg", *also], programs=["bin/" + name], made=["out/%s.raw" % name])
            return graph_of([step(0, ["cc", name + ".c"], [name + ".c", "all.h"]),
                             step(1, ["./bin/" + name], ["bin/" + name, name + ".cfg"], ["bin/" + name], parts=[ran])],
                            made, launcher=launcher)
        whole = product_trace.combine([command("a", ("render.sh",)), command("b", ("other.sh", "settings.env"), ["settings.env"])])
        need = ["a.c", "a.cfg", "all.h", "b.c", "b.cfg", "other.sh", "render.sh", "settings.env"]
        units = by_id(product_manifest.units(whole, need))
        self.assertEqual({name: unit["files"] for name, unit in units.items()},
                         {"shared-1": ["all.h"], "shared-2": ["settings.env"], "unit-a": ["a.c", "a.cfg"],
                          "unit-b": ["b.c", "b.cfg"], "driver": ["other.sh", "render.sh"]})
        # A unit's replay names steps of the whole; what any command's launcher read is the driver's.
        self.assertEqual({name: unit["replay"] for name, unit in units.items()},
                         {"shared-1": [1, 3], "shared-2": [3], "unit-a": [1], "unit-b": [3], "driver": []})
        self.assertEqual((units["shared-2"]["label"], units["driver"]["depends_on"], units["unit-b"]["depends_on"]),
                         ("shared with the launcher", ["shared-2"], ["shared-1", "shared-2"]))
        # One command's graph alone knows nothing of the other film: its files would have no author.
        alone = by_id(product_manifest.units(command("a", ("render.sh",)), need))
        self.assertEqual(alone["driver"]["files"], ["b.c", "b.cfg", "other.sh", "render.sh", "settings.env"])

    def test_a_command_that_is_itself_a_built_program_has_its_sources_as_its_unit(self):
        # The build step made build/render; the command is that program and starts nothing.
        made = {"build/render": {"step": 0, "inputs": ["src/main.c", "src/util.h"]}}
        graph = graph_of([step(0, ["cc", "src/main.c"], ["src/main.c", "src/util.h"])], made, launcher=("build.sh",))
        graph["launcher"]["started"] = ["build/render"]
        units = by_id(product_manifest.units(graph, ["build.sh", "src/main.c", "src/util.h"]))
        self.assertEqual(sorted(units), ["driver", "unit-render"])
        self.assertEqual((units["unit-render"]["files"], units["unit-render"]["programs"], units["unit-render"]["replay"]),
                         (["src/main.c", "src/util.h"], ["build/render"], []))

    def test_groups_of_programs_that_share_different_files_are_different_units(self):
        made = {"bin/a": {"step": 0, "inputs": ["a.c", "all.h", "ab.h"]}, "bin/b": {"step": 1, "inputs": ["b.c", "all.h", "ab.h"]},
                "bin/c": {"step": 2, "inputs": ["all.h"]}}
        graph = graph_of([step(0, ["cc"], ["a.c", "ab.h", "all.h"]), step(1, ["cc"], ["ab.h", "all.h", "b.c"]),
                          step(2, ["cc"], ["all.h"]),
                          step(3, ["bin/a"], ["bin/a"], ["bin/a"]), step(4, ["bin/b"], ["bin/b"], ["bin/b"]),
                          step(5, ["bin/c"], ["bin/c"], ["bin/c"])], made)
        units = product_manifest.units(graph, ["a.c", "ab.h", "all.h", "b.c"])
        found = by_id(units)
        self.assertEqual([(unit["id"], unit["files"], unit["programs"]) for unit in units[:2]],
                         [("shared-1", ["ab.h"], ["bin/a", "bin/b"]), ("shared-2", ["all.h"], ["bin/a", "bin/b", "bin/c"])])
        self.assertEqual(found["unit-a"]["depends_on"], ["shared-1", "shared-2"])
        self.assertEqual(found["shared-2"]["replay"], [3, 4, 5])
        self.assertNotIn("unit-c", found)  # a program without a file of its own has no unit

    def test_two_programs_of_one_name_get_two_ids_and_an_id_holds_only_what_an_id_may(self):
        made = {"one/render": {"step": 0, "inputs": ["one/main.c"]}, "two/render": {"step": 1, "inputs": ["two/main.c"]},
                "bin/my tool@2": {"step": 2, "inputs": ["tool.c"]}}
        graph = graph_of([step(0, ["cc"], ["one/main.c"]), step(1, ["cc"], ["two/main.c"]), step(2, ["cc"], ["tool.c"]),
                          step(3, ["one/render"], [], ["one/render"]), step(4, ["two/render"], [], ["two/render"]),
                          step(5, ["bin/my tool@2"], [], ["bin/my tool@2"])], made)
        units = product_manifest.units(graph, ["one/main.c", "tool.c", "two/main.c"])
        # Two programs of one name are told apart by their directories; an id holds only what an id may.
        self.assertEqual([unit["id"] for unit in units], ["unit-my-tool-2", "unit-one-render", "unit-two-render"])
        self.assertEqual([unit["label"] for unit in units], ["bin/my tool@2", "one/render", "two/render"])
        made["a/one/render"] = made.pop("one/render")
        made["b/one/render"] = {"step": 1, "inputs": ["two/main.c"]}
        again = graph_of([step(0, ["cc"], ["one/main.c"]), step(1, ["cc"], ["two/main.c"]),
                          step(3, ["a/one/render"], [], ["a/one/render"]), step(4, ["b/one/render"], [], ["b/one/render"])],
                         made)
        self.assertEqual([unit["id"] for unit in product_manifest.units(again, ["one/main.c", "two/main.c"])],
                         ["unit-one-render", "unit-one-render-2"])  # the same directory name too: numbered

    def test_without_a_graph_there_is_one_unit_a_top_directory_and_the_tops_own_files_are_the_driver(self):
        units = product_manifest.units(None, USED + ["docs/README.md"], {name: 7 for name in USED})
        self.assertEqual([(unit["id"], unit["files"]) for unit in units],
                         [("unit-docs", ["docs/README.md"]), ("unit-src", ["src/common.h", "src/scene_a.c", "src/scene_b.c"]),
                          ("unit-tools", ["tools/score.py"]), ("driver", ["render.sh"])])
        self.assertEqual([(unit["replay"], unit["programs"], unit["depends_on"]) for unit in units], [([], [], [])] * 4)
        self.assertEqual([unit["tokens"] for unit in units], [0, 21, 7, 7])

    def test_the_tokens_of_a_file_are_a_number_or_its_entry_of_a_measurements_inventory(self):
        inventory = {"src/common.h": {"category": "source", "tokens": 40, "lines": 9}, "src/scene_a.c": 15,
                     "src/scene_b.c": {"category": "source", "lines": 3}, "render.sh": None}
        units = by_id(product_manifest.units(sample(), USED, inventory))
        self.assertEqual([units[name]["tokens"] for name in ("shared-1", "unit-scene_a", "unit-scene_b", "unit-score", "driver")],
                         [40, 15, 0, 0, 0])


class SplitTests(unittest.TestCase):
    """A unit that is larger than one author's scope: by its directories, then by its files."""

    def test_a_unit_of_one_folder_is_cut_by_files_in_the_order_of_their_paths(self):
        need = USED + ["src/scene_a.h", "src/scene_big.c", "src/zz.c"]
        tokens = {"render.sh": 5, "src/common.h": 10, "src/scene_a.c": 40, "src/scene_a.h": 30, "src/scene_b.c": 40,
                  "src/scene_big.c": 150, "src/zz.c": 20, "tools/score.py": 10}
        units = product_manifest.units(None, need, tokens, set(need) - {"src/zz.c"}, limit=100)
        self.assertEqual([(unit["id"], unit["files"], unit["tokens"]) for unit in units], [
            ("unit-src-part1", ["src/common.h", "src/scene_a.c", "src/scene_a.h"], 80),  # the header with its source
            ("unit-src-part2", ["src/scene_b.c"], 40),
            ("unit-src-part3", ["src/scene_big.c"], 150),   # over the limit by itself: a part alone
            ("unit-src-part4", ["src/zz.c"], 20),
            ("unit-tools", ["tools/score.py"], 10), ("driver", ["render.sh"], 5)])
        parts = units[:4]
        self.assertEqual([(part["part_of"], part["depends_on"], part["wide"], part["wide_tokens"]) for part in parts],
                         [("unit-src", [], [], 0)] * 3 + [("unit-src", [], ["src/zz.c"], 20)])
        self.assertNotIn("part_of", units[4])
        self.assertEqual([part["label"] for part in parts], ["src, part %d" % number for number in (1, 2, 3, 4)])
        # A limit under every file: each name of files is a part, the first one too (no part is empty).
        alone = product_manifest.units(None, need, tokens, limit=5)
        self.assertEqual([unit["files"] for unit in alone if unit.get("part_of") == "unit-src"],
                         [["src/common.h"], ["src/scene_a.c", "src/scene_a.h"], ["src/scene_b.c"], ["src/scene_big.c"],
                          ["src/zz.c"]])

    def test_the_parts_keep_what_the_unit_had_and_a_unit_with_nothing_to_cut_it_by_stays_whole(self):
        tokens = {"render.sh": 5, "src/common.h": 300, "src/scene_a.c": 150, "src/scene_b.c": 20, "tools/score.py": 10}
        whole = product_manifest.units(sample(), USED, tokens)
        # Every unit of the sample is one file: over the limit or not, none is cut and none is changed.
        self.assertEqual(product_manifest.units(sample(), USED, tokens, limit=100), whole)
        graph = sample()
        graph["made"]["build/scene_a"]["inputs"].append("src/extra.c")  # the first scene has two sources of its own
        units = product_manifest.units(graph, USED + ["src/extra.c"], dict(tokens, **{"src/extra.c": 150}), limit=160)
        found = by_id(units)
        self.assertEqual(sorted(found), ["driver", "shared-1", "unit-scene_a-part1", "unit-scene_a-part2", "unit-scene_b",
                                         "unit-score"])
        self.assertEqual((found["unit-scene_a-part1"]["files"], found["unit-scene_a-part2"]["files"]),
                         (["src/extra.c"], ["src/scene_a.c"]))
        for part in ("unit-scene_a-part1", "unit-scene_a-part2"):
            self.assertEqual((found[part]["programs"], found[part]["replay"], found[part]["depends_on"], found[part]["part_of"]),
                             (["build/scene_a"], [4], ["shared-1"], "unit-scene_a"))
        self.assertNotIn("part_of", found["shared-1"])

    def test_what_depended_on_a_split_unit_depends_on_every_part_of_it(self):
        graph = sample()
        for program in ("build/scene_a", "build/scene_b"):
            graph["made"][program]["inputs"].append("src/common2.h")
        tokens = {"render.sh": 5, "src/common.h": 90, "src/common2.h": 90, "src/scene_a.c": 20, "src/scene_b.c": 20,
                  "tools/score.py": 10}
        found = by_id(product_manifest.units(graph, USED + ["src/common2.h"], tokens, limit=100))
        self.assertEqual(sorted(name for name in found if name.startswith("shared")), ["shared-1-part1", "shared-1-part2"])
        self.assertEqual(found["unit-scene_a"]["depends_on"], ["shared-1-part1", "shared-1-part2"])
        self.assertEqual(found["shared-1-part1"]["depends_on"], [])  # the parts of one unit: no edge among them

    def test_a_unit_is_split_by_the_directories_below_the_one_its_files_share(self):
        need = ["pkg/main.py", "pkg/core/a.py", "pkg/core/b.py", "pkg/io/r.py", "pkg/io/deep/x.py", "pkg/io/deep/y.py",
                "pkg/tiny/t.py", "pkg/huge/one/p.py", "pkg/huge/one/q.py", "pkg/huge/two/z.py"]
        tokens = {"pkg/main.py": 3000, "pkg/core/a.py": 3000, "pkg/core/b.py": 3000, "pkg/io/r.py": 2500,
                  "pkg/io/deep/x.py": 400, "pkg/io/deep/y.py": 400, "pkg/tiny/t.py": 500, "pkg/huge/one/p.py": 5000,
                  "pkg/huge/one/q.py": 5000, "pkg/huge/two/z.py": 4000}
        units = product_manifest.units(None, need, tokens, limit=7000)
        self.assertEqual([(unit["id"], unit["label"], unit["files"], unit["tokens"]) for unit in units], [
            ("unit-pkg", "pkg", ["pkg/main.py", "pkg/tiny/t.py"], 3500),          # what lies there, and a small folder
            ("unit-pkg-core", "pkg/core", ["pkg/core/a.py", "pkg/core/b.py"], 6000),
            ("unit-pkg-huge-one-part1", "pkg/huge/one, part 1", ["pkg/huge/one/p.py"], 5000),  # still over: by files
            ("unit-pkg-huge-one-part2", "pkg/huge/one, part 2", ["pkg/huge/one/q.py"], 5000),
            ("unit-pkg-huge-two", "pkg/huge/two", ["pkg/huge/two/z.py"], 4000),
            ("unit-pkg-io", "pkg/io", ["pkg/io/deep/x.py", "pkg/io/deep/y.py", "pkg/io/r.py"], 3300)])
        self.assertEqual({unit["part_of"] for unit in units}, {"unit-pkg"})
        whole = product_manifest.units(None, need, tokens, limit=100000)
        self.assertEqual([unit["id"] for unit in whole], ["unit-pkg"])
        self.assertEqual(product_manifest.units(None, need, tokens), whole)       # no limit: as it was
        self.assertEqual([unit["id"] for unit in product_manifest.units(None, need, None, limit=7000)], ["unit-pkg"])

    def test_parts_made_by_directories_depend_on_each_other_as_their_files_name_each_other(self):
        scratch = tempfile.TemporaryDirectory(prefix="nanolize-split-test-")
        self.addCleanup(scratch.cleanup)
        root = Path(scratch.name)
        files = {"app/main.py": "import core.engine\nfrom app.io import reader\nfrom . import util\n",
                 "app/util.py": "x = 1\n",
                 # two dots: the package above, not the module of the same name beside this file
                 "app/core/engine.py": "from ..io.reader import read\nfrom .. import shared\nimport os\n",
                 "app/core/shared.py": "nearer = 1\n", "app/shared/__init__.py": "far = 1\n",
                 "app/io/reader.py": "import helpers\n", "app/io/helpers.py": "def f(): pass\n",
                 "app/ring/a.py": "from app.loop import b\n", "app/loop/b.py": "from app.ring import a\n",
                 "app/c/x.c": '#include "../h/x.h"\n#include "deep.h"\n#include <stdio.h>\n', "app/h/x.h": "int x;\n",
                 "app/third/inc/deep.h": "int d;\n",
                 "app/web/ui.ts": "import { f } from '../lib/fmt';\nconst g = require('./local');\n",
                 "app/web/local.js": "", "app/lib/fmt.ts": "export const f = 1;\n", "app/doc/notes.md": "see app/core\n"}
        for name, text in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text, encoding="utf-8")
        tokens = {name: 3000 for name in files}
        units = by_id(product_manifest.units(None, sorted(files), tokens, limit=7000, root=root))
        edges = {name: unit["depends_on"] for name, unit in units.items() if unit["depends_on"]}
        self.assertEqual(edges, {
            "unit-app": ["unit-app-core", "unit-app-io"],        # from the top, and from the directory the script lies in
            "unit-app-core": ["unit-app-io", "unit-app-shared"], # two dots up: the package app/shared, not core/shared.py
            "unit-app-c": ["unit-app-h", "unit-app-third"],      # a quoted include: beside the file, and by its path's ending
            "unit-app-web": ["unit-app-lib"]})                   # a relative import of a script
        self.assertEqual((units["unit-app-ring"]["depends_on"], units["unit-app-loop"]["depends_on"]), ([], []))  # a ring
        without = by_id(product_manifest.units(None, sorted(files), tokens, limit=7000))
        self.assertEqual({name: unit["depends_on"] for name, unit in without.items() if unit["depends_on"]}, {})


class ProductDoctorTests(unittest.TestCase):
    @patch.dict(os.environ, {"NANOLIZE_CHECK_EXECUTOR": "local"})
    def test_doctor_reports_static_product_issues(self):
        from nanolize.doctor import task_doctor

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / "film"
            product_sample.project(root)
            product = json.loads(product_sample.PRODUCT.read_text(encoding="utf-8"))
            manifest = product_manifest.manifest(root, product)
            for code, change in (
                ("product_output_committed", {"outputs": ["src/common.h"]}),
                ("product_output_below_file", {"outputs": ["render.sh/film.mp4"]}),
                ("product_program_missing", {"argv": ["./missing.sh"]}),
                ("product_units_missing", None),
            ):
                with self.subTest(code=code):
                    invalid = copy.deepcopy(manifest)
                    if change is None:
                        invalid["capabilities"] = invalid["capabilities"][:1]  # Only the fileless root.
                    else:
                        invalid["product"]["commands"][0].update(change)
                    report = task_doctor(root, manifest=invalid, runner_argv=[os.sys.executable])
                    item = next(row for row in report["items"] if row["id"] == "product_commands")
                    self.assertEqual((report["status"], item["status"]), ("blocked", "blocked"))
                    self.assertEqual(report["executed_commands"], [])
                    self.assertEqual([issue["code"] for issue in item["detail"]["issues"]], [code])

    @patch.dict(os.environ, {"NANOLIZE_CHECK_EXECUTOR": "local"})
    def test_doctor_uses_the_render_contract_without_running_it(self):
        from nanolize import cli
        from nanolize.doctor import task_doctor

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / "film"
            product_sample.project(root)
            product = json.loads(product_sample.PRODUCT.read_text(encoding="utf-8"))
            manifest = product_manifest.manifest(root, product)
            source, runner = root.parent / "manifest.json", root.parent / "runner.json"
            source.write_text(json.dumps(manifest), encoding="utf-8")
            runner.write_text(json.dumps([os.sys.executable]), encoding="utf-8")
            for tool in (None, "/example/strace"):
                with self.subTest(tool=tool), patch.object(product_trace, "strace_path", return_value=tool), \
                     patch.object(product_trace, "usable", side_effect=AssertionError("ran a trace probe")):
                    printed = io.StringIO()
                    with redirect_stdout(printed):
                        status = cli.main(["doctor", str(root), "--capabilities", str(source),
                                           "--runner", str(runner), "--json"])
                    report = json.loads(printed.getvalue())
                    self.assertEqual((status, report["status"]), (0, "ready_for_authorized_execution"))
                    self.assertEqual(report["executed_commands"], [])
                    item = next(row for row in report["items"] if row["id"] == "product_commands")
                    self.assertEqual(item["detail"], {"commands": len(product["commands"]), "strace_found": bool(tool),
                                                      "issues": []})
                    self.assertEqual("all Git-tracked files" in item["action"], not tool)
            blocked = task_doctor(root, manifest=manifest, runner_argv=[os.sys.executable],
                                  requirements={"files": ["missing.dat"]})
            self.assertEqual(blocked["status"], "blocked")


class TreeTests(unittest.TestCase):
    """A copy of the sample project with a font and a link added; the graph says the render read both."""

    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="nanolize-manifest-test-")
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve() / "film"
        product_sample.project(self.root, commit=False)
        (self.root / "assets").mkdir()
        (self.root / "assets" / "font.bin").write_bytes(b"\x00\x01\x02font" * 40)
        os.symlink("src/common.h", self.root / "current.h")
        self.product = json.loads(product_sample.PRODUCT.read_text(encoding="utf-8"))
        self.graph = sample()
        self.graph["read"] = sorted(self.graph["read"] + ["assets/font.bin"])
        self.graph["links"] = ["current.h"]

    def test_the_need_set_is_split_into_text_carried_files_and_links(self):
        found = product_manifest.survey(self.root, self.graph)
        self.assertEqual(found["need"], sorted(USED + ["assets/font.bin", "current.h"]))
        self.assertEqual(found["need_wide"], sorted(WIDE + ["assets/font.bin", "current.h"]))
        self.assertEqual((found["text"], found["carry"], found["links"]), (WIDE, ["assets/font.bin"], ["current.h"]))
        self.assertEqual((found["left_out"], found["unlisted"]), (OUTSIDE, []))
        self.assertEqual(sorted(found["tokens"]), WIDE)
        self.assertTrue(all(count > 0 for count in found["tokens"].values()))
        units = by_id(found["units"])
        self.assertEqual(units["unit-scene_a"]["tokens"], found["tokens"]["src/scene_a.c"])
        self.assertEqual(sorted(name for unit in found["units"] for name in unit["files"]), WIDE)
        self.assertEqual(sorted(name for unit in found["units"] for name in unit["wide"]), ["tools/preview.py"])

    def test_without_a_graph_every_file_of_the_repository_is_needed(self):
        found = product_manifest.survey(self.root)
        self.assertEqual(found["left_out"], [])
        self.assertEqual(found["carry"], ["assets/font.bin"])
        self.assertEqual(found["links"], ["current.h"])
        self.assertEqual(found["text"], sorted(USED + list(product_sample.UNUSED)))
        self.assertEqual([unit["id"] for unit in found["units"]], ["unit-docs", "unit-src", "unit-tools", "driver"])

    def test_the_manifest_has_a_required_root_a_capability_a_unit_and_the_carried_files(self):
        manifest = product_manifest.manifest(self.root, self.product, self.graph, name="sample film")
        self.assertEqual(sorted(manifest), ["capabilities", "carry", "checks", "goal", "name", "product", "schema_version"])
        self.assertEqual((manifest["schema_version"], manifest["name"], manifest["checks"], manifest["carry"]),
                         (1, "sample film", [], ["assets/font.bin"]))
        self.assertIs(manifest["product"], self.product)
        root, *rest = manifest["capabilities"]
        self.assertEqual(root, {"id": "product", "label": "the rendered product", "parent": None, "required": True,
                                "description": "", "paths": [], "depends_on": []})
        self.assertEqual([(node["id"], node["parent"], node["required"], node["paths"], node["depends_on"]) for node in rest],
                         [("shared-1", "product", False, ["src/common.h"], []),
                          ("unit-scene_a", "product", False, ["src/scene_a.c"], ["shared-1"]),
                          ("unit-scene_b", "product", False, ["src/scene_b.c"], ["shared-1"]),
                          ("unit-score", "product", False, ["tools/preview.py", "tools/score.py"], []),
                          ("driver", "product", False, ["render.sh"], [])])
        self.assertEqual(product_manifest.manifest(self.root, self.product, self.graph)["name"], "film")
        again = product_manifest.manifest(self.root, self.product, name="x", found=product_manifest.survey(self.root, self.graph))
        self.assertEqual(again["capabilities"], manifest["capabilities"])

    def test_the_survey_and_the_manifest_take_the_graphs_of_several_commands_as_one(self):
        # The sample's command twice, as two declared commands that run the same programs: the same need set,
        # the same units and manifest; a unit's replay names the steps of both commands, numbered through.
        whole = product_trace.combine([self.graph, self.graph])
        one, both = product_manifest.survey(self.root, self.graph), product_manifest.survey(self.root, whole)
        self.assertEqual({key: value for key, value in both.items() if key != "units"},
                         {key: value for key, value in one.items() if key != "units"})
        self.assertEqual([dict(unit, replay=None) for unit in both["units"]], [dict(unit, replay=None) for unit in one["units"]])
        self.assertEqual((by_id(one["units"])["unit-score"]["replay"], by_id(both["units"])["unit-score"]["replay"]), ([6], [6, 14]))
        self.assertEqual(product_manifest.manifest(self.root, self.product, whole, name="x")["capabilities"],
                         product_manifest.manifest(self.root, self.product, self.graph, name="x")["capabilities"])

    def test_the_generated_manifest_is_planned_with_every_text_file_of_the_need_set_owned(self):
        manifest = product_manifest.manifest(self.root, self.product, self.graph)
        plan = plan_capabilities(self.root, copy.deepcopy(manifest))
        self.assertTrue(plan["size_measurement"]["complete"], plan["size_measurement"]["warnings"])
        self.assertEqual(plan["size_measurement"]["edition"], "product")
        self.assertEqual(sorted(plan["size_measurement"]["inventory"]), WIDE)
        self.assertEqual(sorted(plan["inventory"]), WIDE)
        owned = sorted(name for node in plan["capabilities"] for name in node["files"])
        self.assertEqual(owned, WIDE)  # every text file of the wide need set once, none unowned
        excluded = plan["size_measurement"]["excluded_files"]
        self.assertEqual(excluded["assets/font.bin"]["category"], "carried")
        self.assertEqual({excluded[name]["category"] for name in OUTSIDE}, {"outside"})
        self.assertEqual(plan["size_measurement"]["total_tokens"],
                         sum(product_manifest.survey(self.root, self.graph)["tokens"].values()))

    def test_a_manifest_whose_units_were_split_is_planned_with_every_file_owned_once(self):
        found = product_manifest.survey(self.root, self.graph, limit=150)
        parts = [unit for unit in found["units"] if unit.get("part_of")]
        self.assertTrue(parts)
        self.assertTrue(all(unit["tokens"] <= 150 or len(unit["files"]) == 1 for unit in found["units"]))
        manifest = product_manifest.manifest(self.root, self.product, self.graph, limit=150)
        self.assertEqual([node["id"] for node in manifest["capabilities"]][1:], [unit["id"] for unit in found["units"]])
        plan = plan_capabilities(self.root, manifest)
        self.assertTrue(plan["size_measurement"]["complete"], plan["size_measurement"]["warnings"])
        self.assertEqual(sorted(name for node in plan["capabilities"] for name in node["files"]), WIDE)

    def test_the_manifest_made_without_a_graph_is_planned_too(self):
        manifest = product_manifest.manifest(self.root, self.product)
        plan = plan_capabilities(self.root, manifest)
        self.assertTrue(plan["size_measurement"]["complete"], plan["size_measurement"]["warnings"])
        self.assertEqual(sorted(plan["inventory"]), sorted(USED + list(product_sample.UNUSED)))

    def git(self, *arguments):
        return subprocess.run(["git", "-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid",
                               "-c", "commit.gpgsign=false", *arguments], cwd=self.root, check=True, capture_output=True,
                              text=True).stdout

    def test_a_file_that_only_lies_in_a_git_tree_is_no_file_of_the_repository(self):
        self.git("init", "--quiet", "--initial-branch=main")
        self.git("add", "--all")
        self.git("commit", "--quiet", "--message", "the original")
        (self.root / "src" / "scratch.c").write_text("int scratch;\n", encoding="utf-8")  # untracked, not ignored
        (self.root / "notes.txt").write_text("a note\n", encoding="utf-8")
        self.graph["read"] = sorted(self.graph["read"] + ["src/scratch.c"])
        found = product_manifest.survey(self.root, self.graph)
        self.assertEqual(found["text"], WIDE)
        self.assertNotIn("src/scratch.c", found["left_out"] + found["need_wide"] + found["unlisted"])
        whole = product_manifest.survey(self.root)  # without a graph: what Git holds, not what lies in the tree
        self.assertEqual(whole["text"], sorted(USED + list(product_sample.UNUSED)))
        self.assertEqual(sorted(name for unit in whole["units"] for name in unit["files"]), whole["text"])
        plan = plan_capabilities(self.root, product_manifest.manifest(self.root, self.product, found=whole))
        self.assertNotIn("src/scratch.c", plan["inventory"])

    def test_a_tracked_file_below_a_directory_no_snapshot_lists_is_left_out_and_counted(self):
        (self.root / "vendor" / "lib").mkdir(parents=True)
        (self.root / "vendor" / "lib" / "x.h").write_text("#define X 1\n", encoding="utf-8")
        (self.root / "vendor" / "lib" / "unused.h").write_text("#define Y 1\n", encoding="utf-8")
        self.git("init", "--quiet", "--initial-branch=main")
        self.git("add", "--all", "--force")
        self.git("commit", "--quiet", "--message", "the original")
        self.assertIn("vendor/lib/x.h", self.git("ls-files"))
        self.graph["read"] = sorted(self.graph["read"] + ["vendor/lib/x.h"])
        found = product_manifest.survey(self.root, self.graph)
        self.assertEqual(found["unlisted"], ["vendor/lib/x.h"])  # used by the render, and no manifest can name it
        self.assertEqual((found["text"], found["carry"]), (WIDE, ["assets/font.bin"]))
        self.assertNotIn("vendor/lib/x.h", found["need_wide"] + found["left_out"])
        plan = plan_capabilities(self.root, product_manifest.manifest(self.root, self.product, found=found))
        self.assertTrue(plan["size_measurement"]["complete"])
        self.assertEqual(product_manifest.survey(self.root)["unlisted"], ["vendor/lib/unused.h", "vendor/lib/x.h"])

    def test_a_plain_folder_inside_another_repository_is_not_listed_by_that_repository(self):
        outer = self.root.parent
        subprocess.run(["git", "init", "--quiet"], cwd=outer, check=True, capture_output=True)
        found = product_manifest.survey(self.root, self.graph)  # the folder is not the top of that repository
        self.assertEqual((found["text"], found["unlisted"]), (WIDE, []))

    def test_files_with_the_same_bytes_are_grouped(self):
        (self.root / "src" / "copy_a.c").write_bytes((self.root / "src" / "scene_a.c").read_bytes())
        (self.root / "tools" / "again.c").write_bytes((self.root / "src" / "scene_a.c").read_bytes())
        (self.root / "docs" / "other.md").write_bytes((self.root / "docs" / "README.md").read_bytes())
        (self.root / "empty_one").write_bytes(b"")
        (self.root / "empty_two").write_bytes(b"")
        size = (self.root / "src" / "scene_b.c").stat().st_size
        (self.root / "same_size").write_bytes(b"x" * size)
        names = ["src/scene_a.c", "src/copy_a.c", "tools/again.c", "src/scene_b.c", "same_size", "docs/README.md",
                 "docs/other.md", "empty_one", "empty_two", "current.h", "src/common.h", "docs", "no/such/file"]
        self.assertEqual(product_manifest.duplicates(self.root, names),
                         [["docs/README.md", "docs/other.md"], ["src/copy_a.c", "src/scene_a.c", "tools/again.c"]])
        self.assertEqual(product_manifest.duplicates(self.root, ["src/scene_a.c", "src/scene_b.c"]), [])


class MergeTests(unittest.TestCase):
    """Copies of one header in two scene directories, and what the graph says of who read them."""

    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="nanolize-merge-test-")
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve() / "film"
        for name, text in (("a/vec.h", "#pragma once\nstatic int vec;\n"), ("b/vec.h", "#pragma once\nstatic int vec;\n"),
                           ("c/deep/vec.h", "#pragma once\nstatic int vec;\n"), ("a/main.c", '#include "vec.h"\n/* a */\n'),
                           ("b/main.c", '#include "vec.h"\n/* b */\n'), ("c/deep/main.c", '#include "vec.h"\n/* c */\n'),
                           ("a/table.txt", "1 2 3\n"), ("b/table.txt", "1 2 3\n"),
                           ("a/shader.inc", "color = 1;\n"), ("b/shader.inc", "color = 1;\n"),
                           ("a/cfg.h", "#define N 1\n"), ("b/cfg.h", "#define N 1\n")):
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_text(text)
        self.files = sorted(str(path.relative_to(self.root)) for path in self.root.rglob("*") if path.is_file())
        self.headers = [name for name in self.files if name.endswith("vec.h")]
        made = {"bin/a": {"step": 0, "inputs": ["a/main.c", "a/vec.h", "a/cfg.h"]},
                "bin/b": {"step": 1, "inputs": ["b/main.c", "b/vec.h", "b/cfg.h"]},
                "bin/c": {"step": 2, "inputs": ["c/deep/main.c", "c/deep/vec.h"]},
                "out/a.raw": {"step": 3, "inputs": ["bin/a", "a/shader.inc", "a/table.txt"]}}
        self.graph = graph_of([
            step(0, ["cc", "a/main.c"], ["a/cfg.h", "a/main.c", "a/vec.h"]),
            step(1, ["cc", "b/main.c"], ["b/cfg.h", "b/main.c", "b/vec.h"]),
            step(2, ["cc", "c/deep/main.c"], ["c/deep/main.c", "c/deep/vec.h"]),
            step(3, ["bin/a"], ["a/shader.inc", "a/table.txt", "bin/a"], ["bin/a"]),
            step(4, ["bin/b"], ["b/shader.inc", "b/table.txt", "bin/b"], ["bin/b"]),
            step(5, ["bin/c"], ["bin/c"], ["bin/c"])], made, launcher=("render.sh", "b/cfg.h"))
        # The programs whose processes read each file: the compiler's own for what is compiled, the scenes for
        # what they read while they ran, the launcher's shell.
        self.graph["readers"] = {**{name: ["cc1"] for name in self.files if name.endswith((".h", ".c"))},
                                 "c/deep/vec.h": ["x86_64-linux-gnu-g++-12", "cc1plus"], "b/cfg.h": ["cc1", "dash"],
                                 "a/shader.inc": ["a"], "a/table.txt": ["a"], "b/shader.inc": ["b"], "b/table.txt": ["b"],
                                 "render.sh": ["dash"]}

    def test_a_copy_that_only_build_steps_read_becomes_one_line_that_includes_the_kept_copy(self):
        found = product_manifest.merges(self.root, self.graph, self.headers)
        self.assertEqual(found, [
            {"keep": "a/vec.h", "replace": "b/vec.h", "steps": [1], "text": '#include "../a/vec.h"\n'},
            {"keep": "a/vec.h", "replace": "c/deep/vec.h", "steps": [2], "text": '#include "../../a/vec.h"\n'}])
        self.assertEqual(product_manifest.merges(self.root, self.graph, ["a/vec.h", "a/main.c"]), [])  # no copies

    def test_what_a_program_reads_as_data_what_the_launcher_read_and_what_is_no_c_file_is_left(self):
        found = {merge["replace"]: merge["keep"] for merge in product_manifest.merges(self.root, self.graph, self.files)}
        # Left: the shaders (a program of the tree read them while it ran), the tables (no file the preprocessor
        # reads), and the copy the launcher itself read, which is therefore the one that is kept.
        self.assertEqual(found, {"b/vec.h": "a/vec.h", "c/deep/vec.h": "a/vec.h", "a/cfg.h": "b/cfg.h"})
        without = dict(self.graph, launcher=dict(self.graph["launcher"], reads=["render.sh"]),
                       readers=dict(self.graph["readers"], **{"b/cfg.h": ["cc1"]}))
        self.assertEqual({merge["replace"]: merge["keep"] for merge in product_manifest.merges(self.root, without, self.files)},
                         {"b/vec.h": "a/vec.h", "c/deep/vec.h": "a/vec.h", "b/cfg.h": "a/cfg.h"})

    def test_a_copy_whose_own_includes_lead_elsewhere_from_the_kept_copys_directory_is_left(self):
        for name in ("a/vec.h", "b/vec.h", "c/deep/vec.h"):
            (self.root / name).write_text('#pragma once\n#include "util.h"\n#include <math.h>\n')
        (self.root / "a/util.h").write_text("#define U 1\n")
        (self.root / "b/util.h").write_text("#define U 2\n")
        files = self.headers
        self.assertEqual([merge["replace"] for merge in product_manifest.merges(self.root, self.graph, files)], [])
        (self.root / "b/util.h").write_text("#define U 1\n")  # now the same bytes from both directories
        (self.root / "c/deep/util.h").write_text("#define U 1\n")
        found = product_manifest.merges(self.root, self.graph, files)
        self.assertEqual([merge["replace"] for merge in found], ["b/vec.h", "c/deep/vec.h"])
        (self.root / "c/deep/util.h").unlink()  # a file from the kept copy's directory, none from the copy's
        self.assertEqual([merge["replace"] for merge in product_manifest.merges(self.root, self.graph, files)], ["b/vec.h"])

    def test_a_copy_of_another_kind_and_one_a_program_of_the_tree_was_given_are_left(self):
        for name in ("a/rules.mk", "b/rules.mk"):  # read by the build steps alone, and no file a #include can stand in
            (self.root / name).write_text("CFLAGS = -O2\n")
        self.graph["steps"][0]["reads"].append("a/rules.mk")
        self.graph["steps"][1]["reads"].append("b/rules.mk")
        self.graph["readers"].update({"a/rules.mk": ["cc1"], "b/rules.mk": ["cc1"]})
        files = self.headers + ["a/rules.mk", "b/rules.mk"]
        self.assertEqual([merge["replace"] for merge in product_manifest.merges(self.root, self.graph, files)],
                         ["b/vec.h", "c/deep/vec.h"])
        # A generator of the tree reads a header as data and what it writes is compiled: no build step.
        # (the copy it reads is the one that stays as it is; the copy the compiler reads becomes the line)
        made = {"bin/gen": {"step": 0, "inputs": ["gen.c"]}, "gen/t.h": {"step": 1, "inputs": ["bin/gen", "b/vec.h"]},
                "bin/a": {"step": 2, "inputs": ["a/main.c", "gen/t.h", "a/vec.h"]}}
        graph = graph_of([step(0, ["cc", "gen.c"], ["gen.c"]), step(1, ["bin/gen", "b/vec.h"], ["b/vec.h", "bin/gen"], ["bin/gen"]),
                          step(2, ["cc", "a/main.c"], ["a/main.c", "a/vec.h", "gen/t.h"]), step(3, ["bin/a"], ["bin/a"], ["bin/a"])],
                         made)
        graph["readers"] = {"a/vec.h": ["cc1"], "b/vec.h": ["gen"], "a/main.c": ["cc1"], "gen.c": ["cc1"]}
        found = product_manifest.merges(self.root, graph, ["a/vec.h", "b/vec.h"])
        self.assertEqual([(merge["keep"], merge["replace"]) for merge in found], [("b/vec.h", "a/vec.h")])

    def test_what_a_copy_reaches_is_followed_to_any_depth(self):
        # Review trace2, finding 6: vec.h includes detail.h, which includes conf.h; the folders' detail.h are the
        # same bytes and their conf.h are not, so the copy in b/ reaches another file than the one it would include.
        for folder, value in (("a", 1), ("b", 2), ("c/deep", 1)):
            (self.root / folder / "vec.h").write_text('#pragma once\n#include "detail.h"\n')
            (self.root / folder / "detail.h").write_text('#import "conf.h"\n')
            (self.root / folder / "conf.h").write_text("#define CONF %d\n" % value)
        self.assertEqual([merge["replace"] for merge in product_manifest.merges(self.root, self.graph, self.headers)],
                         ["c/deep/vec.h"])
        (self.root / "b/conf.h").write_text("#define CONF 1\n")
        self.assertEqual([merge["replace"] for merge in product_manifest.merges(self.root, self.graph, self.headers)],
                         ["b/vec.h", "c/deep/vec.h"])
        # Files that include each other in a ring end the search and are the same.
        for folder in ("a", "b", "c/deep"):
            (self.root / folder / "conf.h").write_text('#include "vec.h"\n')
        self.assertEqual([merge["replace"] for merge in product_manifest.merges(self.root, self.graph, self.headers)],
                         ["b/vec.h", "c/deep/vec.h"])

    def test_a_copy_that_tells_where_it_lies_or_reaches_a_file_that_does_is_left(self):
        def named(text, reached="#define D 1\n"):
            for folder in ("a", "b", "c/deep"):
                (self.root / folder / "vec.h").write_text(text)
                (self.root / folder / "detail.h").write_text(reached)
            return [merge["replace"] for merge in product_manifest.merges(self.root, self.graph, self.headers)]
        plain = '#pragma once\n#include "detail.h"\n#include <math.h>\nstatic int vec;\n'
        self.assertEqual(named(plain), ["b/vec.h", "c/deep/vec.h"])
        for word in ('static const char *at = __FILE__;\n', "const char *base = __BASE_FILE__;\n",
                     "int depth = __INCLUDE_LEVEL__;\n", "#include_next <math.h>\n", "  #  include VEC_CONFIG\n",
                     "#import CONFIG\n"):
            self.assertEqual(named(plain + word), [], word)
            self.assertEqual(named(plain, "#define D 1\n" + word), [], word)  # in a file the copy reaches
        self.assertEqual(named(plain + "/* no __FILE */\n#include <stdio.h>\n"), ["b/vec.h", "c/deep/vec.h"])

    def test_a_copy_that_is_only_comments_is_left(self):
        for folder in ("a", "b", "c/deep"):
            (self.root / folder / "vec.h").write_text("/* The notice every folder carries.\n * All rights reserved. */\n// one more line\n\n")
        self.assertEqual(product_manifest.merges(self.root, self.graph, self.headers), [])
        for folder in ("a", "b", "c/deep"):
            (self.root / folder / "vec.h").write_text("/* The notice. */\nstatic int vec;\n")
        self.assertEqual(len(product_manifest.merges(self.root, self.graph, self.headers)), 2)

    def test_a_copy_that_a_program_other_than_a_compiler_read_is_left(self):
        # Review trace2, finding 6: a generator an interpreter runs reads the header's text in a build step.
        def named(readers):
            graph = dict(self.graph, readers=dict(self.graph["readers"], **{"b/vec.h": readers}))
            return [(merge["keep"], merge["replace"]) for merge in product_manifest.merges(self.root, graph, self.headers)]
        for compiler in ("cc1", "cc1plus", "cc1obj", "gcc", "g++", "c++", "cc", "cpp", "clang", "clang++", "clang-17",
                         "x86_64-linux-gnu-gcc-12", "aarch64-linux-gnu-g++", "tcc", "icx"):
            self.assertEqual(named([compiler]), [("a/vec.h", "b/vec.h"), ("a/vec.h", "c/deep/vec.h")], compiler)
        for other in ("python3.11", "cat", "gen", "ccache", "sh", "gcc-ar", "mycc1"):
            # the copy it read stays as it is, and is the one the others are merged into
            self.assertEqual(named(["cc1", other]), [("b/vec.h", "a/vec.h"), ("b/vec.h", "c/deep/vec.h")], other)
        self.assertEqual(named([]), [("b/vec.h", "a/vec.h"), ("b/vec.h", "c/deep/vec.h")])  # no reader is told of it
        silent = {key: value for key, value in self.graph.items() if key != "readers"}
        self.assertEqual(product_manifest.merges(self.root, silent, self.headers), [])  # a graph that does not say

    def test_a_copy_that_a_step_which_builds_nothing_checked_for_is_left(self):
        # The scene of step 4 asks for its header's size while it renders: only compilers read the text, but the
        # merged copy would be another size. The copy stays, and is the one the others are merged into.
        for build in (1, 2):  # two more compiles read a/vec.h: it is the copy most steps read
            self.graph["steps"][build]["reads"].append("a/vec.h")
        self.assertEqual([(merge["keep"], merge["replace"]) for merge in product_manifest.merges(self.root, self.graph, self.headers)],
                         [("a/vec.h", "b/vec.h"), ("a/vec.h", "c/deep/vec.h")])
        self.graph["steps"][4]["probed"].append("b/vec.h")
        self.assertEqual([(merge["keep"], merge["replace"]) for merge in product_manifest.merges(self.root, self.graph, self.headers)],
                         [("b/vec.h", "a/vec.h"), ("b/vec.h", "c/deep/vec.h")])

    def test_a_copy_the_launcher_itself_checked_for_is_left(self):
        # The launcher asked for the header's size (no program read its text but the compiler): the merged copy
        # would be another size. The copy stays, and is the one the others are merged into.
        self.assertEqual([(merge["keep"], merge["replace"]) for merge in product_manifest.merges(self.root, self.graph, self.headers)],
                         [("a/vec.h", "b/vec.h"), ("a/vec.h", "c/deep/vec.h")])
        self.graph["launcher"]["probed"] = ["b/vec.h"]
        self.assertEqual([(merge["keep"], merge["replace"]) for merge in product_manifest.merges(self.root, self.graph, self.headers)],
                         [("b/vec.h", "a/vec.h"), ("b/vec.h", "c/deep/vec.h")])

    def test_a_merge_across_units_makes_the_copys_unit_depend_on_the_kept_copys(self):
        # Review trace2, finding 12.
        def unit(ident, files, depends_on=()):
            return {"id": ident, "label": ident, "files": files, "depends_on": list(depends_on), "programs": [], "replay": []}
        units = [unit("shared-1", ["all.h"]), unit("unit-a", ["a/main.c", "a/vec.h", "a/cfg.h"], ["shared-1"]),
                 unit("unit-b", ["b/main.c", "b/vec.h", "b/cfg.h"], ["shared-1"]),
                 unit("unit-c", ["c/deep/vec.h", "c/deep/x.h"], ["unit-b"])]
        merge = [{"keep": "a/vec.h", "replace": "b/vec.h", "steps": [1], "text": "x"},
                 {"keep": "a/vec.h", "replace": "c/deep/vec.h", "steps": [2], "text": "x"},
                 {"keep": "c/deep/x.h", "replace": "c/deep/y.h", "steps": [2], "text": "x"},      # a file no unit owns
                 {"keep": "b/cfg.h", "replace": "a/cfg.h", "steps": [0], "text": "x"},            # would close a ring
                 {"keep": "c/deep/x.h", "replace": "c/deep/vec.h", "steps": [2], "text": "x"}]    # inside one unit
        before = json.dumps(units)
        tied, kept = product_manifest.tied(units, merge)
        self.assertEqual(json.dumps(units), before)  # the units given are not changed
        self.assertEqual({one["id"]: one["depends_on"] for one in tied},
                         {"shared-1": [], "unit-a": ["shared-1"], "unit-b": ["shared-1", "unit-a"],
                          "unit-c": ["unit-a", "unit-b"]})
        self.assertEqual([(one["keep"], one["replace"]) for one in kept],
                         [("a/vec.h", "b/vec.h"), ("a/vec.h", "c/deep/vec.h"), ("c/deep/x.h", "c/deep/vec.h")])
        # A ring through a third unit is seen too, and an edge that is there already is not added again.
        ring = [unit("u1", ["one.h"], ["u2"]), unit("u2", ["two.h"], ["u3"]), unit("u3", ["three.h"])]
        self.assertEqual(product_manifest.tied(ring, [{"keep": "one.h", "replace": "three.h"}])[1], [])
        again, kept = product_manifest.tied(ring, [{"keep": "two.h", "replace": "one.h"}])
        self.assertEqual((again[0]["depends_on"], len(kept)), (["u2"], 1))

    def test_an_include_that_is_found_beside_neither_copy_changes_nothing(self):
        for name in self.headers:
            (self.root / name).write_text('#pragma once\n#include "config/elsewhere.h"\n')
        self.assertEqual([merge["replace"] for merge in product_manifest.merges(self.root, self.graph, self.headers)],
                         ["b/vec.h", "c/deep/vec.h"])

    def test_a_copy_whose_name_would_break_the_include_line_is_left(self):
        for odd in ('odd"name.h', "two\nlines.h"):
            names = ["a/" + odd, "b/" + odd]
            for at, name in enumerate(names):
                (self.root / name).write_text("static int odd;\n")
                self.graph["steps"][at]["reads"].append(name)
                self.graph["readers"][name] = ["cc1"]
            self.assertEqual(product_manifest.merges(self.root, self.graph, names), [], odd)
        plain = ["a/plain.h", "b/plain.h"]  # the same files under a name an include line can hold
        for at, name in enumerate(plain):
            (self.root / name).write_text("static int odd;\n")
            self.graph["steps"][at]["reads"].append(name)
            self.graph["readers"][name] = ["cc1"]
        self.assertEqual([merge["replace"] for merge in product_manifest.merges(self.root, self.graph, plain)], ["b/plain.h"])

    def test_a_copy_below_a_linked_directory_is_not_written_outside_the_tree(self):
        outside = self.root.parent / "outside"
        outside.mkdir()
        (outside / "vec.h").write_text((self.root / "a/vec.h").read_text())
        os.symlink(outside, self.root / "linked")
        merge = [{"keep": "a/vec.h", "replace": "linked/vec.h", "steps": [1], "text": '#include "../a/vec.h"\n'}]
        self.assertEqual(product_manifest.merged(self.root, merge), [])
        self.assertEqual((outside / "vec.h").read_text(), (self.root / "a/vec.h").read_text())

    def test_the_copy_most_steps_read_is_kept(self):
        self.graph["steps"][2]["reads"].append("b/vec.h")
        found = product_manifest.merges(self.root, self.graph, self.headers)
        self.assertEqual([(merge["keep"], merge["replace"]) for merge in found],
                         [("b/vec.h", "a/vec.h"), ("b/vec.h", "c/deep/vec.h")])

    def test_the_merges_are_written_where_the_copy_is_still_the_same(self):
        found = product_manifest.merges(self.root, self.graph, self.headers)
        (self.root / "c/deep/vec.h").write_text("#pragma once\nstatic int vec; /* an author was here */\n")
        self.assertEqual(product_manifest.merged(self.root, found), ["b/vec.h"])
        self.assertEqual((self.root / "b/vec.h").read_text(), '#include "../a/vec.h"\n')
        self.assertIn("an author was here", (self.root / "c/deep/vec.h").read_text())
        self.assertEqual(product_manifest.merged(self.root, found), [])  # nothing is the same as the kept copy now
        os.unlink(self.root / "b/vec.h")
        os.symlink("../a/vec.h", self.root / "b/vec.h")
        self.assertEqual(product_manifest.merged(self.root, found), [])

    @unittest.skipIf(not __import__("shutil").which("cc"), "the merge is compiled where a C compiler is")
    def test_a_program_built_from_the_merged_copy_is_the_program_it_was(self):
        for name in ("a", "b"):
            (self.root / name / "main.c").write_text('#include <stdio.h>\n#include "vec.h"\n'
                                                     'int main(void) { printf("%d\\n", vec + N_OF); return 0; }\n')
            (self.root / name / "vec.h").write_text("#pragma once\n#define N_OF 41\nstatic int vec = 1;\n")

        def said(name):
            target = self.root / ("prog_" + name)
            subprocess.run(["cc", "-o", str(target), name + "/main.c"], cwd=self.root, check=True, capture_output=True,
                           env={"PATH": "/usr/bin:/bin"})
            return subprocess.run([str(target)], capture_output=True, text=True, check=True).stdout
        before = said("b")
        self.assertEqual(product_manifest.merged(self.root, product_manifest.merges(self.root, self.graph, self.headers)),
                         ["b/vec.h"])  # the third copy was not rewritten above: it is no copy any more
        self.assertEqual((self.root / "b/vec.h").read_text(), '#include "../a/vec.h"\n')
        self.assertEqual((before, said("b")), ("42\n", "42\n"))


def untraceable():
    for _ in range(3):  # a trial that fails on a loaded machine is tried again before the live tests are skipped
        ok, why = product_trace.usable()
        if ok:
            break
    return product_sample.missing() or (None if ok else "no trace here: " + why)


@unittest.skipIf(untraceable(), untraceable())
class SampleMergeTests(unittest.TestCase):
    def test_the_samples_film_is_the_same_after_its_copies_are_merged(self):
        from nanolize import product_video
        scratch = tempfile.TemporaryDirectory(prefix="nanolize-merge-sample-")
        self.addCleanup(scratch.cleanup)
        tree = Path(scratch.name).resolve() / "film"
        product_sample.project(tree, commit=False)
        for scene in ("a", "b"):  # each scene has its own copy of one header
            (tree / "src" / scene).mkdir()
            (tree / "src" / scene / "tint.h").write_text("static inline double tint(double v) { return v; }\n")
            product_sample.edit(tree, "src/scene_%s.c" % scene, '#include "common.h"',
                                '#include "common.h"\n#include "%s/tint.h"' % scene)
        env = {**os.environ, "FFMPEG": product_video.tools()["ffmpeg"]}
        log = Path(scratch.name) / "trace.log"
        done = subprocess.run(["bash", "-c", 'ulimit -u 4096; exec "$@"', "_", *product_trace.wrap(["./render.sh"], log)],
                              cwd=tree, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=300)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        graph = product_trace.graph(log, tree)
        before = product_video.fingerprint(tree / "out" / "film-64.mp4")["digest"]
        tracked = [*product_sample.USED, *product_sample.UNUSED, "src/a/tint.h", "src/b/tint.h"]
        need = product_trace.need(graph, tracked, listings=False)
        self.assertIn("src/b/tint.h", need)
        found = product_manifest.merges(tree, graph, need)
        self.assertEqual([(merge["keep"], merge["replace"], merge["text"]) for merge in found],
                         [("src/a/tint.h", "src/b/tint.h", '#include "../a/tint.h"\n')])
        self.assertEqual(product_manifest.merged(tree, found), ["src/b/tint.h"])
        film = product_sample.render(tree)  # the whole render again, with the merged copy
        self.assertEqual(product_video.fingerprint(film)["digest"], before)


if __name__ == "__main__":
    unittest.main()
