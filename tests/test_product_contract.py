# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The product block of a manifest (product_contract): its shape, its bounds and its readers.

A block is normalized in one place, and every refusal is one sentence that names the field. What
a review of a product manifest cannot be made with is one sentence too (``refusal``), and only
for what its caller named.
"""
import copy
import unittest

from nanolize import product_contract
from nanolize.product_contract import normalize


def block(**changes):
    """A valid block: one probe and two full commands, a build step and an environment."""
    made = {
        "kind": "video",
        "build": [{"argv": ["make", "-j8"], "timeout": 300, "env": {"CC": "gcc"}, "network": True}],
        "env": {"LANG": "C"},
        "commands": [
            {"id": "film-small", "tier": "probe", "argv": ["./render.sh", "384"], "outputs": ["out/film-384.mp4"]},
            {"id": "film", "tier": "full", "argv": ["./render.sh"], "outputs": ["out/film.mp4", "out/film.wav"],
             "cpus": 8, "gpus": 1, "timeout": 1800, "env": {"THREADS": "8"},
             "limits": {"processes": 4096, "memory_mb": 8192}},
            {"id": "film-4k", "argv": ["./render.sh", "3840"], "outputs": ["out/film-3840.mp4"]},
        ],
    }
    made.update(changes)
    return made


def command(**changes):
    return {"id": "film", "argv": ["./render.sh"], "outputs": ["out/film.mp4"], **changes}


class NormalizeTests(unittest.TestCase):
    def refused(self, value, words):
        with self.assertRaises(ValueError) as caught:
            normalize(value)
        message = str(caught.exception)
        self.assertTrue(message.startswith("Manifest product"), message)
        self.assertIn(words, message)
        self.assertNotIn("\n", message)  # one sentence

    def test_a_block_is_kept_as_it_is_written_with_the_defaults_filled_in(self):
        given = block()
        before = copy.deepcopy(given)
        made = normalize(given)
        self.assertEqual(given, before)  # the caller's own is not changed
        self.assertEqual(made, {
            "kind": "video",
            "build": [{"argv": ["make", "-j8"], "timeout": 300, "env": {"CC": "gcc"}, "network": True}],
            "env": {"LANG": "C"},
            "commands": [
                {"id": "film-small", "tier": "probe", "argv": ["./render.sh", "384"], "outputs": ["out/film-384.mp4"],
                 "gpus": 0, "timeout": 600},
                {"id": "film", "tier": "full", "argv": ["./render.sh"], "outputs": ["out/film.mp4", "out/film.wav"],
                 "cpus": 8, "gpus": 1, "timeout": 1800, "env": {"THREADS": "8"},
                 "limits": {"processes": 4096, "memory_mb": 8192}},
                {"id": "film-4k", "tier": "full", "argv": ["./render.sh", "3840"], "outputs": ["out/film-3840.mp4"],
                 "gpus": 0, "timeout": 600},
            ],
        })
        self.assertEqual(normalize(made), made)  # a normalized block reads as itself
        made["commands"][0]["argv"].append("x")
        self.assertEqual(given, before)  # and shares nothing with what it was made from

    def test_the_smallest_block_has_one_full_command(self):
        self.assertEqual(normalize({"kind": "video", "commands": [command()]}), {
            "kind": "video", "build": [],
            "commands": [{"id": "film", "tier": "full", "argv": ["./render.sh"], "outputs": ["out/film.mp4"],
                          "gpus": 0, "timeout": 600}]})

    def test_what_is_left_out_or_empty_is_not_kept(self):
        made = normalize(block(env={}, build=[{"argv": ["make"], "network": False, "env": {}}]))
        self.assertNotIn("env", made)
        self.assertEqual(made["build"], [{"argv": ["make"], "timeout": 900}])
        for key in ("cpus", "env", "limits"):
            self.assertNotIn(key, made["commands"][0])

    def test_the_block_and_its_kind(self):
        for value in (None, [], "video", 3):
            self.refused(value, "the block is an object {kind, accept, build, env, commands, segment, space}")
        self.refused(block(match="exact"), "unknown field match")
        self.refused(block(match="exact", other=1), "unknown fields match, other")
        for kind in (None, "image", ["video"], "Video"):
            self.refused(block(kind=kind), "kind must be video")

    def test_what_a_film_is_held_to_is_kept_only_where_the_manifest_names_it(self):
        self.assertNotIn("accept", normalize(block()))
        self.assertNotIn("accept", normalize(block(accept=None)))
        for value in ("visual", "exact"):
            self.assertEqual(normalize(block(accept=value))["accept"], value)
        self.assertEqual(normalize(normalize(block(accept="exact"))), normalize(block(accept="exact")))
        for value in ("Exact", "", "tolerance", "pictures", 1, True, ["exact"], {"mode": "exact"}):
            with self.subTest(value=value):
                self.refused(block(accept=value), "accept must be visual or exact: what a candidate's film is held to")

    def test_the_commands_list(self):
        for value in (None, [], {}, "x", [command(id="c%d" % index, outputs=["o%d" % index]) for index in range(17)]):
            self.refused(block(commands=value), "commands must be a list of 1 to 16 commands")
        self.assertEqual(len(normalize(block(commands=[command(id="c%d" % index, outputs=["o%d" % index])
                                                       for index in range(16)]))["commands"]), 16)
        self.refused(block(commands=["./render.sh"]), "command #1: a command is an object")
        self.refused(block(commands=[command(network=True)]), "command #1: unknown field network")

    def test_a_command_id(self):
        for value in (None, "", "Film", "-film", "film_small", "f" * 41, 3):
            self.refused(block(commands=[command(id=value)]), "command #1: id must be 1 to 40 of the characters")
        self.assertEqual(normalize(block(commands=[command(id="4k-" + "f" * 37)]))["commands"][0]["id"], "4k-" + "f" * 37)
        self.refused(block(commands=[command(), command(outputs=["out/other.mp4"])]),
                     "command #2: id film is the id of two commands")

    def test_the_tiers(self):
        for value in ("quick", "", None, 1):
            with self.subTest(value=value):
                if value is None:
                    self.assertEqual(normalize(block(commands=[command(tier=None)]))["commands"][0]["tier"], "full")
                else:
                    self.refused(block(commands=[command(tier=value)]), "command film: tier must be probe or full")
        self.refused(block(commands=[command(tier="probe")]), "at least one command of the tier full")
        self.refused(block(commands=[command(id="a", tier="probe", outputs=["a"]),
                                     command(id="b", tier="probe", outputs=["b"]), command()]),
                     "at most one command of the tier probe")

    def test_argv(self):
        for value in (None, [], "./render.sh", [""], ["./render.sh", 3], ["./render.sh", "a\x00b"]):
            self.refused(block(commands=[command(argv=value)]), "command film: argv must be a nonempty list of strings")
            self.refused(block(build=[{"argv": value}]), "build step #1: argv must be a nonempty list of strings")
        for value in (["./render.sh"] * 4097, ["./render.sh", "x" * 32769]):
            self.refused(block(commands=[command(argv=value)]),
                         "command film: argv holds at most 4096 arguments of at most 32768 characters each")
        self.assertEqual(len(normalize(block(commands=[command(argv=["./render.sh", "x" * 32768] * 2048)]))
                             ["commands"][0]["argv"]), 4096)

    def test_outputs_are_files_below_the_tree(self):
        for value in (None, [], "out/film.mp4", ["out/film.mp4"] * 2, ["o%d" % index for index in range(9)],
                      ["/tmp/film.mp4"], ["../film.mp4"], ["out/../film.mp4"], ["out//film.mp4"], ["./film.mp4"],
                      ["out/"], ["."], [""], [".git/film.mp4"], ["out\\film.mp4"], ["out/fi\nlm.mp4"], [3]):
            with self.subTest(value=value):
                self.refused(block(commands=[command(outputs=value)]),
                             "command film: outputs must list 1 to 8 distinct relative paths of files below the tree")
        self.assertEqual(len(normalize(block(commands=[command(outputs=["o%d" % index for index in range(8)])]))
                             ["commands"][0]["outputs"]), 8)

    def test_no_output_lies_under_the_name_a_kept_render_holds_its_pictures_by(self):
        # A kept render holds the pictures its encoder read under PICTURES, beside its outputs: an output there
        # would be written over them.
        self.assertEqual(product_contract.PICTURES, "@pictures")
        # In any letter case: a file system may hold "@Pictures" as the same name. The refusal names the rule.
        for value in ("@pictures/film.mp4", "@pictures/a/film.mp4", "@pictures", "@Pictures/film.mp4", "@PICTURES/film.mp4",
                      "@pICTURES", "@Pictures/a/film.mp4"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError) as refusal:
                    normalize(block(commands=[command(outputs=[value])]))
                self.assertEqual(str(refusal.exception), (
                    "Manifest product command film: outputs must list 1 to 8 distinct relative paths of files below the "
                    "tree, which this run makes (at most 1024 characters, no control or direction character, none under "
                    "@pictures/ in any letter case)"))
                self.assertFalse(product_contract.is_output_path(value))
        # The ranged form's and the space's outputs are held to the same rule, in the same words.
        self.refused(block(segment={"command": "film", "argv": ["./render.sh", "{first}", "{count}"],
                                    "outputs": ["@Pictures/part.mp4"]}),
                     "segment: outputs must list 1 to 8 distinct relative paths of files below the tree, which this run makes "
                     "(at most 1024 characters, no control or direction character, none under @pictures/ in any letter case)")
        self.assertFalse(product_contract.is_output_path("@PICTURES/film-{value}.mp4"))
        # Only at the top, and only the whole name.
        for value in ("out/@pictures/film.mp4", "out/@Pictures/film.mp4", "@pictures.mp4", "@Pictures.mp4", "@picture/film.mp4",
                      "pictures/film.mp4", "Pictures/film.mp4"):
            with self.subTest(value=value):
                self.assertEqual(normalize(block(commands=[command(outputs=[value])]))["commands"][0]["outputs"], [value])
                self.assertTrue(product_contract.is_output_path(value))

    def test_an_output_path_is_what_it_looks_like_in_a_record(self):
        refused = ("out/a\x7f.mp4", "out/a\u0085.mp4", "out/a\u2028.mp4", "out/a\u202egpm.4pm",  # controls, a line end, a turn
                   "out/a\u200b.mp4", ".GIT/film.mp4", "out/.Git/film.mp4",
                   "out/e\u0301.mp4",  # one name, spelled with a letter and a mark apart
                   "o" * 1025)
        for value in refused:
            with self.subTest(value=value[:24]):
                self.refused(block(commands=[command(outputs=[value])]), "command film: outputs must list 1 to 8 distinct")
        taken = ["out/\u00e9.mp4", "out/a b.mp4", "out/-rf", "out/film (final).mp4", "o" * 1024]
        self.assertEqual(normalize(block(commands=[command(outputs=taken)]))["commands"][0]["outputs"], taken)

    def test_no_file_is_the_output_of_two_commands_and_none_lies_below_another(self):
        self.refused(block(commands=[command(), command(id="again")]),
                     "command again: outputs names out/film.mp4, which is an output of command film")
        self.refused(block(commands=[command(), command(id="below", outputs=["out/film.mp4/part"])]),
                     "command below: outputs names out/film.mp4/part, which lies on the path of out/film.mp4, an output "
                     "of command film")
        self.refused(block(commands=[command(), command(id="above", outputs=["out"])]),
                     "command above: outputs names out, which lies on the path of out/film.mp4")
        self.refused(block(commands=[command(outputs=["out/a", "out/a/b"])]), "outputs names out/a/b")
        # A name that only begins like another is a file of its own.
        normalize(block(commands=[command(), command(id="other", outputs=["out/film.mp4.txt", "out/film"])]))

    def test_the_numbers_of_a_command(self):
        for value in (0, 1025, True, 2.0, "8"):
            self.refused(block(commands=[command(cpus=value)]), "command film: cpus must be an integer from 1 to 1024")
        for value in (-1, 65, True, 1.0):
            self.refused(block(commands=[command(gpus=value)]), "command film: gpus must be an integer from 0 to 64")
        for value in (0, 0.5, 14401, True, "600", float("inf"), float("nan")):
            self.refused(block(commands=[command(timeout=value)]),
                         "command film: timeout must be a number of seconds from 1 to 14400")
            self.refused(block(build=[{"argv": ["make"], "timeout": value}]),
                         "build step #1: timeout must be a number of seconds from 1 to 14400")
        made = normalize(block(commands=[command(cpus=1024, gpus=64, timeout=14400)]))["commands"][0]
        self.assertEqual((made["cpus"], made["gpus"], made["timeout"]), (1024, 64, 14400))
        self.assertEqual(normalize(block(commands=[command(timeout=1.5)]))["commands"][0]["timeout"], 1.5)

    def test_limits(self):
        for value in ({}, [], {"processes": 15}, {"processes": 1000001}, {"memory_mb": 63}, {"memory_mb": 2.0},
                      {"processes": True}, {"files": 3}, {"processes": 64, "files": 3}):
            self.refused(block(commands=[command(limits=value)]), "command film: limits is an object {processes, memory_mb}")
        self.assertEqual(normalize(block(commands=[command(limits={"memory_mb": 64})]))["commands"][0]["limits"],
                         {"memory_mb": 64})

    def test_env(self):
        for value in ([], "A=b", {"1A": "b"}, {"A-B": "c"}, {"A": 1}, {"A": "b\x00"}, {3: "b"},
                      {"N%d" % index: "v" for index in range(65)}):
            with self.subTest(value=value):
                self.refused(block(env=value), "product: env must map at most 64 environment variable names")
                self.refused(block(commands=[command(env=value)]), "command film: env must map")
                self.refused(block(build=[{"argv": ["make"], "env": value}]), "build step #1: env must map")
        self.refused(block(env={"A": "b" * 32769}), "product: env must map at most 64 environment variable names to "
                                                    "string values of at most 32768 characters")
        self.refused(block(env={"A": "b", "NANOLIZE_FFMPEG": "/bin/true"}),
                     "env names NANOLIZE_FFMPEG, a setting of the verifier's own")
        self.assertEqual(list(normalize(block(env={"B": "2", "A": "1"}))["env"]), ["A", "B"])  # one block, one spelling

    def test_build_steps(self):
        for value in ({}, "make", [{"argv": ["make"]}] * 9):
            self.refused(block(build=value), "build must be a list of at most 8 steps {argv, timeout, env, network}")
        self.refused(block(build=["make"]), "build step #1: a build step is an object {argv, timeout, env, network}")
        self.refused(block(build=[{"argv": ["make"]}, {"argv": ["make"], "cpus": 4}]), "build step #2: unknown field cpus")
        self.refused(block(build=[{"argv": ["make"], "network": "yes"}]), "build step #1: network must be true or false")
        self.assertEqual(len(normalize(block(build=[{"argv": ["make"]}] * 8))["build"]), 8)

    def test_a_segment_is_the_ranged_form_of_a_command(self):
        segment = {"command": "film-small", "argv": ["./render.sh", "384", "--start", "{first}", "--frames={count}"],
                   "outputs": ["out/part.mp4"]}
        self.assertEqual(normalize(block(segment=segment))["segment"], {**segment, "timeout": 600})
        self.assertNotIn("command", normalize(block(segment={key: segment[key] for key in ("argv", "outputs")}))["segment"])
        for value in ("nope", ["film-small"], {"id": "film-small"}, 3):
            self.refused(block(segment={**segment, "command": value}), "segment: command must be the id of the command")
        self.refused(block(segment={**segment, "argv": ["./render.sh", "{first}"]}),
                     "segment: argv must name {first} and {count}")
        self.refused(block(segment={**segment, "tier": "probe"}), "segment: unknown field tier")
        self.refused(block(segment={**segment, "outputs": []}), "segment: outputs must list")
        # What the ranged form writes is no command's output, nor a file below one.
        self.refused(block(segment={**segment, "outputs": ["out/film.mp4"]}),
                     "segment: outputs names out/film.mp4, which is an output of command film")
        self.refused(block(segment={**segment, "outputs": ["out/film-384.mp4/part.mp4"]}),
                     "segment: outputs names out/film-384.mp4/part.mp4, which lies on the path of out/film-384.mp4")
        self.refused(block(segment="./render.sh"), "segment: the ranged form of a command is an object")

    def test_a_space_is_a_parameter_with_a_range_or_a_list(self):
        space = {"argv": ["./render.sh", "{value}"], "outputs": ["out/film-{value}.mp4"]}
        ranged = normalize(block(space={**space, "range": {"from": 320, "to": 3840, "step": 4}, "cpus": 8}))["space"]
        self.assertEqual(ranged, {**space, "range": {"from": 320, "to": 3840, "step": 4}, "samples": 2, "cpus": 8,
                                  "gpus": 0, "timeout": 600})
        several = [320, "wide", 640, 800, 1024, 1280, "tall", "square"]
        listed = normalize(block(space={**space, "values": several, "samples": 1, "timeout": 60}))["space"]
        self.assertEqual((listed["values"], listed["samples"], listed["timeout"]), (several, 1, 60))
        self.assertEqual(normalize(block(space={**space, "range": {"from": 1, "to": 8}}))["space"]["range"],
                         {"from": 1, "to": 8, "step": 1})
        self.refused(block(space=space), "space: says which values the parameter takes by exactly one of range and values")
        self.refused(block(space={**space, "values": [1, 2], "range": {"from": 1, "to": 2}}), "exactly one of range and values")
        self.refused(block(space={**space, "argv": ["./render.sh"], "values": [1, 2]}), "space: argv must name {value}")
        for value in ({"from": 2, "to": 2}, {"from": 1}, {"from": 1, "to": 9, "step": 0}, {"from": 1.0, "to": 2},
                      {"from": 1, "to": 2, "by": 1}, [1, 2],
                      # ... and none so large that a reader of JSON could take it for another, or that it cannot be counted.
                      {"from": 0, "to": 2 ** 53 + 1}, {"from": -2 ** 53 - 1, "to": 0}, {"from": 0, "to": 2 ** 63},
                      {"from": 0, "to": 9, "step": 2 ** 53 + 1}):
            self.refused(block(space={**space, "range": value}), "space: range is an object {from, to, step}")
        self.assertEqual(normalize(block(space={**space, "range": {"from": -2 ** 53, "to": 2 ** 53}}))["space"]["samples"], 2)
        # A value is written into an argument and into a path: a number or a plain word, and no two written the same.
        for value in ([1], [1, 1], [1, 2.5], [1, ""], "12", list(range(65)), [1, "1"], ["../../x", "y"], ["a/b", "c"],
                      ["-rf", "x"], [".hidden", "x"], ["a b", "c"], ["w" * 65, "x"], [1, 2 ** 53 + 1]):
            self.refused(block(space={**space, "values": value}), "space: values must list 2 to 64 distinct")
        words = ["wide", "4k-2", "v1.5_b", 320, "a", "b", "c", -(2 ** 53)]
        self.assertEqual(normalize(block(space={**space, "values": words}))["space"]["values"], words)
        # Nor is what its renders write a command's output, or the ranged form's.
        self.refused(block(space={**space, "values": [1, 2], "outputs": ["out/film.wav"]}),
                     "space: outputs names out/film.wav, which is an output of command film")
        segment = {"argv": ["./render.sh", "{first}", "{count}"], "outputs": ["out/film-{value}.mp4"]}
        self.refused(block(segment=segment, space={**space, "values": [1, 2]}),
                     "space: outputs names out/film-{value}.mp4, which is an output of segment")
        for value in (0, 3, True):  # no more than there are values, and no more than four
            self.refused(block(space={**space, "values": [1, 2], "samples": value}), "space: samples must be an integer")
        self.refused(block(space={**space, "values": list(range(9)), "samples": 5}), "samples must be an integer from 1 to 4")

    def test_a_space_is_refused_where_the_freeze_could_not_draw_from_it(self):
        space = {"argv": ["./render.sh", "{value}"], "outputs": ["out/film-{value}.mp4"]}
        # Two values that are drawn write files of their own: every path of the space names the value.
        for outputs in (["out/space.mp4"], ["out/film-{value}.mp4", "out/space.log"]):
            self.refused(block(space={**space, "outputs": outputs, "range": {"from": 1, "to": 99}}),
                         "space: outputs must name {value} in every path where more than one value is drawn (samples)")
        one = normalize(block(space={**space, "outputs": ["out/space.mp4"], "range": {"from": 1, "to": 99}, "samples": 1}))
        self.assertEqual(one["space"]["outputs"], ["out/space.mp4"])
        # The draw is unknown only among clearly more values than are drawn: eight, or four for each one drawn.
        self.refused(block(space={**space, "values": [320, 640]}),
                     "space: leaves 2 values that no declared command renders, and at least 8 are needed (8, or 4 for each "
                     "of its samples where that is more)")
        self.refused(block(space={**space, "range": {"from": 1, "to": 11}, "samples": 3}),
                     "space: leaves 11 values that no declared command renders, and at least 12 are needed")
        self.assertEqual(normalize(block(space={**space, "range": {"from": 1, "to": 12}, "samples": 3}))["space"]["samples"], 3)
        # A value that a declared command renders is none of them: by its command line, however that is spelled ...
        listed = [384, 3840, 1, 2, 3, 4, 5, 6, 7]
        self.refused(block(space={**space, "values": listed}), "space: leaves 7 values that no declared command renders")
        spelled = {"argv": ["./render.sh", "--width", "{value}"], "outputs": ["out/w/{value}.mp4"], "values": listed}
        commands = [command(id="small", tier="probe", argv=["./render.sh", "--width=384"], outputs=["out/small.mp4"]),
                    command(argv=["./render.sh", "--width", "03840"])]
        self.refused(block(commands=commands, space=spelled), "space: leaves 7 values that no declared command renders")
        self.assertEqual(normalize(block(commands=commands, space={**spelled, "values": [*listed, 8]}))["space"]["samples"], 2)
        # ... or by the file it writes.
        files = {"argv": ["./render.sh", "{value}"], "outputs": ["out/film-{value}.mp4"], "range": {"from": 3833, "to": 3840}}
        self.refused(block(space=files), "space: leaves 7 values that no declared command renders")


class MalformedTests(unittest.TestCase):
    """Whatever stands where a value of the block stands, the answer is the block or one refusal."""

    ODD = (None, True, 0, -1, 1.5, float("nan"), "", "x", [], [[]], [{}], {}, {"a": []}, [None], ["x", ["y"]],
           {"x": {"y": []}})

    def places(self, value, prefix=()):
        yield prefix
        if isinstance(value, dict):
            for key in value:
                yield from self.places(value[key], prefix + (key,))
        elif isinstance(value, list):
            for index in range(len(value)):
                yield from self.places(value[index], prefix + (index,))

    def test_a_value_of_any_type_at_any_place_is_taken_or_refused_in_a_sentence(self):
        whole = block(accept="exact",
                      segment={"command": "film", "argv": ["./render.sh", "{first}", "{count}"], "outputs": ["out/p.mp4"]},
                      space={"argv": ["./render.sh", "{value}"], "outputs": ["out/{value}.mp4"], "values": list(range(1, 11))})
        normalize(whole)
        tried = 0
        for place in list(self.places(whole)):
            for odd in self.ODD:
                changed = copy.deepcopy(whole)
                if place:
                    target = changed
                    for key in place[:-1]:
                        target = target[key]
                    target[place[-1]] = odd
                else:
                    changed = odd
                tried += 1
                try:
                    normalize(changed)
                except ValueError as refusal:
                    self.assertTrue(str(refusal).startswith("Manifest product"), (place, odd, str(refusal)))
                except Exception as error:  # a TypeError of a set, a KeyError: no refusal anybody can read
                    self.fail("%r at %r raised %s: %s" % (odd, place, type(error).__name__, error))
        self.assertGreater(tried, 500)


class ReaderTests(unittest.TestCase):
    def test_enabled_is_the_block_in_a_manifest_or_a_configuration(self):
        made = normalize(block())
        self.assertTrue(product_contract.enabled({"product": made}))
        self.assertIs(product_contract.declared({"product": made}), made)
        for other in ({}, {"product": None}, {"manifest": {"product": made}}, {"product": "video"}, None, [], "product"):
            with self.subTest(other=other):
                self.assertFalse(product_contract.enabled(other))
                self.assertIsNone(product_contract.declared(other))

    def test_the_commands_of_a_tier_and_the_probe(self):
        made = normalize(block())
        self.assertEqual([item["id"] for item in product_contract.commands(made)], ["film-small", "film", "film-4k"])
        self.assertEqual([item["id"] for item in product_contract.commands(made, "full")], ["film", "film-4k"])
        self.assertEqual([item["id"] for item in product_contract.commands(made, "probe")], ["film-small"])
        with self.assertRaisesRegex(ValueError, "tier must be probe or full"):
            product_contract.commands(made, "hidden")
        self.assertEqual(product_contract.probe(made)["id"], "film-small")
        # Without a probe the first full command stands in for it.
        self.assertEqual(product_contract.probe(normalize(block(commands=block()["commands"][1:])))["id"], "film")
        product_contract.commands(made)[0]["argv"].append("x")  # a copy
        product_contract.probe(made)["outputs"].clear()
        self.assertEqual(made, normalize(block()))

    def test_what_is_asked_is_the_blocks_accept_and_visual_without_one(self):
        self.assertEqual(product_contract.ACCEPT, "visual")
        self.assertEqual(product_contract.asked(normalize(block())), "visual")
        self.assertEqual(product_contract.asked(normalize(block(accept="visual"))), "visual")
        self.assertEqual(product_contract.asked(normalize(block(accept="exact"))), "exact")
        # A block as it was written, and what is no block: nothing but the two words is ever answered.
        for other in ({}, {"accept": None}, {"accept": "tolerance"}, {"accept": ["exact"]}, None, "exact", []):
            with self.subTest(other=other):
                self.assertEqual(product_contract.asked(other), "visual")

    def test_what_a_receipt_says_of_a_block_is_what_it_asks_and_its_commands(self):
        # Before: a receipt named the commands alone, and a host could not tell from it what the film is held to.
        made = normalize(block())
        said = product_contract.summary(made)
        self.assertEqual(said, {"kind": "video", "accept": "visual", "commands": [
            {"id": "film-small", "tier": "probe", "outputs": ["out/film-384.mp4"]},
            {"id": "film", "tier": "full", "outputs": ["out/film.mp4", "out/film.wav"]},
            {"id": "film-4k", "tier": "full", "outputs": ["out/film-3840.mp4"]}]})
        # What is asked is read as the job reads it (``asked``): the block's own word, and visual for a block without one.
        self.assertNotIn("accept", made)
        for word in product_contract.ACCEPTS:
            self.assertEqual(product_contract.summary(normalize(block(accept=word)))["accept"], word)
        # Nothing else of the block: no argument, no environment, no build step, no limit. And the outputs are copies.
        for hidden in ("argv", "./render.sh", "env", "THREADS", "make", "limits", "4096"):
            self.assertNotIn(hidden, str(said), hidden)
        said["commands"][0]["outputs"].clear()
        self.assertEqual(made, normalize(block()))

    def test_the_record_a_freeze_seals_of_what_the_film_is_held_to(self):
        seal = product_contract.seal_acceptance
        self.assertEqual(seal("exact"), {"asked": "exact", "mode": "exact", "bounds": None, "at": None, "why": None})
        self.assertEqual(seal("visual", "visual", bounds=1, at="pictures"),
                         {"asked": "visual", "mode": "visual", "bounds": 1, "at": "pictures", "why": None})
        for why in product_contract.WHYS:
            self.assertEqual(seal("visual", "exact", why=why),
                             {"asked": "visual", "mode": "exact", "bounds": None, "at": None, "why": why})
        # The reasons the freeze can seal (the table may grow: each has its words, test below).
        self.assertLessEqual({"no_pictures", "no_encoder_command", "encoder_not_repeatable", "no_trace", "pictures_unreadable",
                              "sound_not_repeatable", "hidden_values", "not_measured"}, set(product_contract.WHYS))
        # no_trace is also the reason of a render that was traced and did what a trace does not follow (the plan of
        # the encoder's step answers it for a graph that names such a thing, tests/test_product_encode.py): its words
        # say both, so a result does not tell the owner of a traced render that it was not traced.
        self.assertEqual(product_contract.WHYS["no_trace"], "the renders were not traced, or did what a trace does not "
                                                            "follow, so what the encoder reads is not known")
        for given in (
                dict(asked="tolerance"), dict(asked=None), dict(asked="exact", mode="tolerance"),
                # A job never holds less than was asked, and a mode says one thing.
                dict(asked="exact", mode="visual", bounds=1, at="pictures"),
                dict(asked="exact", why="no_pictures"),
                dict(asked="visual", mode="exact"),                       # visual that is not used says why
                dict(asked="visual", mode="exact", why="because"),
                dict(asked="visual", mode="exact", why=["no_pictures"]),  # (a value that is no name is refused, not an error)
                dict(asked="visual", mode="exact", why={"no_pictures": 1}),
                dict(asked="visual", mode="exact", why="no_pictures", bounds=1),
                dict(asked="visual", mode="exact", why="no_pictures", at="pictures"),
                dict(asked="visual", mode="visual"),                      # the bounds' version and where they are measured
                dict(asked="visual", mode="visual", bounds=1),
                dict(asked="visual", mode="visual", at="pictures"),
                dict(asked="visual", mode="visual", bounds=0, at="pictures"),
                dict(asked="visual", mode="visual", bounds=True, at="pictures"),
                dict(asked="visual", mode="visual", bounds=1.0, at="pictures"),
                dict(asked="visual", mode="visual", bounds=1, at="film"),
                dict(asked="visual", mode="visual", bounds=1, at="pictures", why="no_pictures")):
            with self.subTest(given=given), self.assertRaisesRegex(ValueError, "^acceptance: "):
                seal(**given)

    def test_the_acceptance_of_a_sealed_contract(self):
        read, seal = product_contract.acceptance, product_contract.seal_acceptance
        exact = seal("exact")
        visual = seal("visual", "visual", bounds=1, at="pictures")
        fallen = seal("visual", "exact", why="no_pictures")
        # A contract of before the record: equal frames were asked and are held, under a match that compares frames
        # or under none (a freeze that gave no reference).
        for match in ("exact", "tolerance", None):
            self.assertEqual(read({"match": match}), exact)
            self.assertEqual(product_contract.mode({"match": match}), "exact")
        self.assertEqual(read({}), exact)
        for match, record in (("exact", exact), ("tolerance", exact), ("exact", fallen), ("tolerance", fallen),
                              ("visual", visual), (None, exact), (None, fallen)):
            with self.subTest(match=match, record=record):
                self.assertEqual(read({"match": match, "acceptance": dict(record)}), record)
                self.assertEqual(product_contract.mode({"match": match, "acceptance": dict(record)}), record["mode"])
        for record in (exact, fallen):  # (no key of the match is no match)
            self.assertEqual(read({"acceptance": dict(record)}), record)
        # The match is visual in the mode visual, and in no other.
        for match, record in (("visual", exact), ("visual", fallen), ("exact", visual), ("tolerance", visual)):
            with self.subTest(match=match, record=record), self.assertRaisesRegex(
                    ValueError, "^acceptance: the mode %s does not go with the match %s$" % (record["mode"], match)):
                read({"match": match, "acceptance": dict(record)})
        # ... and nothing else: a visual record in a contract that names no match says two things as well.
        for contract in ({"match": None, "acceptance": dict(visual)}, {"acceptance": dict(visual)}):
            with self.subTest(contract=contract), self.assertRaisesRegex(
                    ValueError, "^acceptance: the mode visual does not go with a contract without a match$"):
                read(contract)
            with self.subTest(contract=contract), self.assertRaises(ValueError):
                product_contract.mode(contract)
        # A match this code does not know goes with no mode, with the record or without it: never an error of
        # another kind, whatever stands in its place.
        for odd in ("fuzzy", "Visual", "EXACT", "", "visual ", ["visual"], ["exact"], {"visual": 1}, 1, 0, True, False):
            for record in (None, exact, fallen, visual):
                contract = {"match": odd, **({} if record is None else {"acceptance": dict(record)})}
                with self.subTest(contract=contract), self.assertRaisesRegex(
                        ValueError, "^acceptance: the mode (exact|visual) does not go with a match that is none of exact, "
                                    "tolerance, visual$"):
                    read(contract)
        for odd in (None, "visual", [], {**visual, "other": 1}, {key: visual[key] for key in visual if key != "why"},
                    {**visual, "mode": "exact"}, {**exact, "asked": "tolerance"}, {**fallen, "why": "because"}):
            with self.subTest(odd=odd), self.assertRaisesRegex(ValueError, "^acceptance: "):
                read({"match": None, "acceptance": odd})
        for other in (None, [], "contract"):
            with self.subTest(other=other), self.assertRaisesRegex(ValueError, "^acceptance: "):
                read(other)
        # A contract that is compared visually and holds no record says two things as well.
        with self.assertRaisesRegex(ValueError, "the mode exact does not go with the match visual"):
            read({"match": "visual"})

    def test_why_a_visual_acceptance_is_not_used_is_said_in_words(self):
        said = product_contract.acceptance_words
        self.assertIsNone(said(product_contract.seal_acceptance("exact")))
        self.assertIsNone(said(product_contract.seal_acceptance("visual", "visual", bounds=1, at="pictures")))
        self.assertEqual(said(product_contract.seal_acceptance("visual", "exact", why="no_pictures")),
                         "visual acceptance was asked and is not used: the frames do not reach the encoder as picture files")
        for why, words in product_contract.WHYS.items():
            with self.subTest(why=why):
                self.assertRegex(why, r"^[a-z][a-z_]*$")
                # Words that go into a sentence: no capital at the start, no stop at the end, one line.
                self.assertRegex(words, r"^[a-z][^\n]*[a-z]$")
                self.assertTrue(said(product_contract.seal_acceptance("visual", "exact", why=why)).endswith(": " + words))

    def test_a_contract_held_visually_has_references_like_any_other(self):
        made = normalize(block())
        commands = {item["id"]: {"reference": {"outputs": {path: {"digest": "d"} for path in item["outputs"]}}}
                    for item in made["commands"]}
        for match in product_contract.MATCHES:
            self.assertEqual(product_contract.referenced({"match": match, "commands": commands}, made), ["film", "film-4k"])
        self.assertIn("visual", product_contract.MATCHES)
        self.assertEqual(product_contract.referenced({"match": "bounds", "commands": commands}, made), [])

    def test_the_environment_of_a_step_is_the_blocks_with_its_own_over_it(self):
        made = normalize(block(env={"LANG": "C", "THREADS": "1"}))
        self.assertEqual(product_contract.environment(made), {"LANG": "C", "THREADS": "1"})
        self.assertEqual(product_contract.environment(made, made["commands"][1]), {"LANG": "C", "THREADS": "8"})
        self.assertEqual(product_contract.environment(made, made["build"][0]), {"LANG": "C", "THREADS": "1", "CC": "gcc"})
        self.assertEqual(product_contract.environment(normalize(block(env={})), made["commands"][0]), {})


class StrategyTests(unittest.TestCase):
    def test_a_product_job_has_its_strategy_and_the_parallel_mode_its_owner_switched_on(self):
        self.assertEqual(product_contract.strategy(), {"name": "product"})
        self.assertEqual(product_contract.strategy({}), {"name": "product"})
        self.assertEqual(product_contract.strategy({"parallel": {"enabled": False}}), {"name": "product"})
        on = product_contract.strategy({"parallel": {"enabled": True, "max_agents": 4}})
        self.assertEqual(on, {"name": "product", "parallel": {"enabled": True, "max_agents": 4, "speculation": 2,
                                                             "widen": True, "layers": False}})
        with self.assertRaisesRegex(ValueError, "controller_policy parallel.max_agents must be an integer from 2 to 8"):
            product_contract.strategy({"parallel": {"enabled": True, "max_agents": 99}})


class RefusalTests(unittest.TestCase):
    """What a review of a product manifest cannot be made with, by the option's name."""

    def test_what_nobody_named_is_refused_for_nothing(self):
        self.assertIsNone(product_contract.refusal({}))
        # The values a review has when its caller says nothing, and every way to say "off".
        self.assertIsNone(product_contract.refusal({
            "strategy": "controller", "controller_policy": None, "performance": None, "pair": None, "carry": None,
            "check_validation": None, "prepare_checks": None, "candidate_checks": None, "installation_checks": None,
            "known_unstable_checks": None, "original_overlap": None, "scope_preset": "core", "retain_percent": 50}))
        for options in ({"strategy": "product"}, {"controller_policy": {}}, {"performance": False}, {"performance": "off"},
                        {"performance": {"enabled": False}}, {"pair": "off"}, {"carry": []}, {"check_validation": False},
                        {"check_validation": {}},  # an interface's word for "the default policy"
                        {"prepare_checks": []}, {"candidate_checks": []}, {"installation_checks": []},
                        {"known_unstable_checks": []}, {"original_overlap": "off"}, {"original_overlap": False},
                        {"original_overlap": {"mode": "off"}}, {"scope_preset": "all"},
                        {"controller_policy": {"parallel": {"enabled": True}}}):
            with self.subTest(options=options):
                self.assertIsNone(product_contract.refusal(options))

    def test_each_option_that_does_not_go_with_a_product_manifest_is_named(self):
        check = [{"name": "one", "argv": ["true"]}]
        for options, words in (
                ({"strategy": "fixed"}, "strategy fixed does not go with a product manifest: its job has the strategy product"),
                ({"controller_policy": {"max_rounds": 5}}, "controller_policy max_rounds does not go with a product manifest"),
                ({"controller_policy": {"parallel": {"enabled": True}, "owner_attends": True, "max_rounds": 5}},
                 "controller_policy max_rounds, owner_attends does not go"),
                ({"controller_policy": "wide"}, "controller_policy does not go with a product manifest"),
                ({"controller_policy": {1: 2, "parallel": {}}}, "controller_policy 1 does not go with a product manifest"),
                ({"performance": True}, "performance does not go with a product manifest"),
                ({"performance": "on"}, "performance does not go"),
                ({"performance": {"tolerance_percent": 30}}, "performance does not go"),
                ({"pair": "on"}, "pair on does not go with a product manifest"),
                ({"carry": ["assets/font.ttf"]}, "carry does not go with a product manifest"),
                ({"check_validation": True}, "check_validation does not go with a product manifest"),
                ({"check_validation": {"design": False}}, "check_validation does not go"),
                ({"prepare_checks": check}, "prepare_checks does not go with a product manifest"),
                ({"candidate_checks": check}, "candidate_checks does not go with a product manifest"),
                ({"installation_checks": check}, "installation_checks does not go with a product manifest"),
                ({"known_unstable_checks": ["one"]}, "known_unstable_checks does not go with a product manifest"),
                ({"original_overlap": "on"}, "original_overlap does not go with a product manifest"),
                ({"original_overlap": "auto"}, "original_overlap does not go"),
                ({"original_overlap": {"max_percent": 30}}, "original_overlap does not go")):
            with self.subTest(options=options):
                sentence = product_contract.refusal(options)
                self.assertIsNotNone(sentence)
                self.assertTrue(sentence.startswith(words), sentence)
                self.assertNotIn("\n", sentence)

    def test_every_option_that_does_not_go_is_named_at_once(self):
        # Only the first was: whoever took it out learned of the next one from the next refusal (#104).
        given = {"pair": "on", "performance": True, "carry": ["assets/font.ttf"], "strategy": "controller"}
        said = [product_contract.refusal({name: given[name]}) for name in ("performance", "pair", "carry")]
        self.assertEqual(product_contract.refusal(given), ". ".join(said))

    def test_a_malformed_option_is_refused_in_its_own_words(self):
        with self.assertRaisesRegex(ValueError, "^performance is true, false"):
            product_contract.refusal({"performance": "fast"})
        with self.assertRaisesRegex(ValueError, "^original_overlap is one of"):
            product_contract.refusal({"original_overlap": "sometimes"})


class ManifestTests(unittest.TestCase):
    """What a manifest that declares a product may hold beside it."""

    def manifest(self, **changes):
        return {"schema_version": 1, "name": "Film", "goal": "Render the film", "checks": [], "carry": ["assets/font.ttf"],
                "capabilities": [{"id": "product", "label": "The film", "required": True},
                                 {"id": "unit-scene", "label": "Scene", "parent": "product", "paths": ["scene.c"]}],
                "product": block(), **changes}

    def test_its_capabilities_its_carried_files_and_nothing_else(self):
        self.assertIsNone(product_contract.require_manifest(self.manifest()))
        without = self.manifest()
        del without["checks"], without["carry"]
        self.assertIsNone(product_contract.require_manifest(without))
        for key, value in (("performance_commands", []), ("untested_capabilities", "keep"), ("carry_reasons", {}),
                           ("carry_causes", {}), ("carried_capabilities", []), ("dropped_capabilities", []),
                           ("original_checks", []), ("build_shells", []), ("understanding", {}), ("knowledge", {}),
                           ("dependency_directories", []), ("asset_directories", []), ("cache_directories", [])):
            with self.subTest(key=key), self.assertRaises(ValueError) as caught:
                product_contract.require_manifest(self.manifest(**{key: value}))
            self.assertTrue(str(caught.exception).startswith("Manifest " + key + " does not go with product: a product "
                                                             "manifest holds schema_version, name, goal, capabilities, "
                                                             "checks, carry and product"), str(caught.exception))

    def test_it_has_no_checks(self):
        with self.assertRaisesRegex(ValueError, "^Manifest checks must be empty beside product: the product commands are "
                                                "the behavior contract"):
            product_contract.require_manifest(self.manifest(checks=[{"name": "one", "argv": ["true"]}]))

    def test_no_capability_of_it_declares_an_interface(self):
        for field, value in (("surface", "internal"), ("surface", "external"), ("interface", ["Public callable render()"]),
                             ("interface_proposed", [])):
            made = self.manifest()
            made["capabilities"][1][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(
                    ValueError, "^Manifest capability unit-scene declares " + field + ", which does not go with product"):
                product_contract.require_manifest(made)


if __name__ == "__main__":
    unittest.main()
