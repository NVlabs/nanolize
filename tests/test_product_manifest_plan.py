# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""A manifest that declares a product, as it is normalized and planned (capabilities).

The block is a field of the manifest: it is normalized with it, is part of its digest and is what
the plan carries. Such a manifest has no checks and none of the fields that belong to them, and
its plan has one selection, all of it. A manifest without the field is planned as it always was.
"""
import copy
import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from nanolize import capabilities, code_size, product_contract
from nanolize.capabilities import plan_capabilities

BLOCK = {"kind": "video", "commands": [
    {"id": "film-small", "tier": "probe", "argv": ["./render.sh", "64"], "outputs": ["out/film-64.mp4"]},
    {"id": "film", "argv": ["./render.sh"], "outputs": ["out/film.mp4"], "cpus": 8}]}


class Project(unittest.TestCase):
    """A small repository that renders: two scene programs, a score script and the launcher."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve() / "film"
        (self.root / "scenes").mkdir(parents=True)
        (self.root / "scenes" / "sea.c").write_text("int sea(int frame) { return frame * 2; }\n")
        (self.root / "scenes" / "shore.c").write_text("int shore(int frame) { return frame + 7; }\n")
        (self.root / "score.py").write_text("def score(frames):\n    return [frame % 5 for frame in range(frames)]\n")
        (self.root / "render.sh").write_text("#!/bin/sh\necho render\n")
        for arguments in (("init", "--quiet", "--initial-branch=main"), ("config", "user.name", "Fixture"),
                          ("config", "user.email", "fixture@example.test"), ("add", "."),
                          ("commit", "--quiet", "-m", "Original")):
            subprocess.run(["git", *arguments], cwd=self.root, check=True, capture_output=True)

    def manifest(self, **changes):
        made = {"schema_version": 1, "name": "Film", "goal": "Render the film", "checks": [],
                "capabilities": [{"id": "product", "label": "The film", "required": True},
                                 {"id": "unit-sea", "label": "Sea", "parent": "product", "paths": ["scenes/sea.c"]},
                                 {"id": "unit-shore", "label": "Shore", "parent": "product", "paths": ["scenes/shore.c"],
                                  "depends_on": ["unit-sea"]},
                                 {"id": "unit-driver", "label": "Driver", "parent": "product",
                                  "paths": ["render.sh", "score.py"]}],
                "product": copy.deepcopy(BLOCK)}
        made.update(changes)
        return made

    def ordinary(self):
        made = self.manifest(checks=[{"name": "score", "argv": ["python3", "-B", "score.py"], "compare": "output",
                                      "capabilities": ["unit-driver"]}])
        del made["product"]
        return made


class ManifestTests(Project):
    def test_the_plan_carries_the_normalized_block_in_its_manifest(self):
        plan = plan_capabilities(self.root, self.manifest())
        self.assertEqual(plan["manifest"]["product"], product_contract.normalize(BLOCK))
        self.assertTrue(product_contract.enabled(plan["manifest"]))
        self.assertEqual(plan["manifest"]["checks"], [])
        self.assertEqual(product_contract.probe(plan["manifest"]["product"])["id"], "film-small")
        # A plan that is made again from its own frozen inputs is the same plan, block included.
        again = capabilities.replan(plan)
        self.assertEqual(again["manifest"], plan["manifest"])
        self.assertEqual(again["manifest_sha256"], plan["manifest_sha256"])

    def test_the_block_is_part_of_the_manifests_digest(self):
        first = plan_capabilities(self.root, self.manifest())
        longer = self.manifest()
        longer["product"]["commands"][1]["timeout"] = 1800
        self.assertNotEqual(plan_capabilities(self.root, longer)["manifest_sha256"], first["manifest_sha256"])
        # Two spellings of one block are one manifest.
        spelled = self.manifest()
        spelled["product"]["commands"][1].update(tier="full", gpus=0, timeout=600)
        spelled["product"]["build"] = []
        self.assertEqual(plan_capabilities(self.root, spelled)["manifest_sha256"], first["manifest_sha256"])

    def test_a_block_that_is_refused_refuses_the_plan_in_its_own_sentence(self):
        broken = self.manifest()
        broken["product"]["commands"][1]["outputs"] = ["/tmp/film.mp4"]
        with self.assertRaisesRegex(ValueError, "^Manifest product command film: outputs must list 1 to 8 distinct"):
            plan_capabilities(self.root, broken)

    def test_a_product_manifest_has_no_checks_and_no_field_of_theirs(self):
        with self.assertRaisesRegex(ValueError, "^Manifest checks must be empty beside product"):
            plan_capabilities(self.root, self.manifest(checks=[{"name": "score", "argv": ["python3", "score.py"]}]))
        for key, value in (("performance_commands", []), ("untested_capabilities", "keep"),
                           ("carry_reasons", {}), ("carried_capabilities", []), ("dropped_capabilities", []),
                           ("build_shells", [])):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "^Manifest " + key + " does not go with product"):
                plan_capabilities(self.root, self.manifest(**{key: value}))
        declared = self.manifest()
        declared["capabilities"][1]["surface"] = "internal"
        with self.assertRaisesRegex(ValueError, "^Manifest capability unit-sea declares surface"):
            plan_capabilities(self.root, declared)
        without = self.manifest()
        del without["checks"]  # left out is empty
        self.assertEqual(plan_capabilities(self.root, without)["manifest"]["checks"], [])

    def test_a_null_block_is_no_block(self):
        plan = plan_capabilities(self.root, {**self.ordinary(), "product": None})
        self.assertNotIn("product", plan["manifest"])
        self.assertEqual(plan["manifest_sha256"], plan_capabilities(self.root, self.ordinary())["manifest_sha256"])


class SelectionTests(Project):
    def test_either_preset_selects_every_unit(self):
        everything = ["product", "unit-driver", "unit-sea", "unit-shore"]
        for preset in (None, "core", "all"):
            with self.subTest(preset=preset):
                plan = plan_capabilities(self.root, self.manifest(), scope_preset=preset)
                self.assertEqual((plan["selection"]["kept"], plan["excluded"], plan["selection"]["removed"]),
                                 (everything, [], []))
                self.assertEqual(plan["selection"]["retained_files"],
                                 ["render.sh", "scenes/sea.c", "scenes/shore.c", "score.py"])
                self.assertEqual(plan["protected_files"], [])
        product_plan = plan["manifest"]
        for preset in ("core", "all"):
            self.assertEqual(capabilities.scope_preset_choices(product_plan, preset), {"locked": [], "excluded": []})
        self.assertEqual(capabilities.scope_preset_choices(product_plan, "core", ["unit-sea"]),
                         {"locked": ["unit-sea"], "excluded": []})
        with self.assertRaisesRegex(ValueError, "scope_preset must be core or all"):
            capabilities.scope_preset_choices(product_plan, "none")
        with self.assertRaisesRegex(ValueError, "Unknown locked capability"):
            capabilities.scope_preset_choices(product_plan, "core", ["nope"])

    def test_no_unit_can_be_left_out(self):
        for excluded in (["unit-shore"], ["unit-driver", "unit-sea"]):
            with self.subTest(excluded=excluded), self.assertRaisesRegex(
                    ValueError, "^A product manifest has no selection: every capability of it is a unit the product's "
                                "renders need, and none can be left out \\(excluded names " + ", ".join(excluded)):
                plan_capabilities(self.root, self.manifest(), excluded=excluded)
        # An empty list is no exclusion. A pin of what is selected anyway says nothing, and the plan keeps none:
        # with and without it there is one plan (so one selection, and one job of a review).
        plan = plan_capabilities(self.root, self.manifest(), excluded=[], locked=["unit-shore"])
        self.assertEqual((plan["excluded"], plan["locked"], len(plan["selection"]["kept"])), ([], [], 4))
        self.assertEqual(plan, plan_capabilities(self.root, self.manifest()))
        with self.assertRaisesRegex(ValueError, "^Unknown locked( or excluded)? capability$"):  # a name is still held
            plan_capabilities(self.root, self.manifest(), locked=["unit-nowhere"])
        with self.assertRaisesRegex(ValueError, "^Unknown locked or excluded capability$"):
            capabilities.replan(plan, locked=["unit-nowhere"])
        # Nor through a saved plan that is made again with another selection.
        with self.assertRaisesRegex(ValueError, "^A product manifest has no selection"):
            capabilities.replan(plan, excluded=["unit-shore"])

    def test_what_the_plan_says_of_itself_is_true_of_a_product(self):
        plan = plan_capabilities(self.root, self.manifest())
        said = " ".join(plan["limitations"])
        for untrue in ("every source file to be mapped", "independent implementation", "remain protected",
                       "retain exclusions", "The host agent authored", "initial rewriting"):
            self.assertNotIn(untrue, said)
        self.assertIn("generated from what the product's renders read", said)
        self.assertIn("Every unit is selected", said)
        self.assertEqual(plan["selection"]["reason"], "Every unit of the product is selected; the size target guides how "
                                                      "far the original is reduced in place")
        self.assertEqual(plan["steps"][0]["reason"], plan["selection"]["reason"])
        # A manifest with checks says what it always said.
        ordinary = plan_capabilities(self.root, self.ordinary())
        self.assertEqual(len(ordinary["limitations"]), 14)
        self.assertIn("Rewrite execution requires every source file to be mapped", " ".join(ordinary["limitations"]))
        self.assertEqual(ordinary["selection"]["reason"],
                         "Selected capabilities are fixed; the source target applies only to their new implementation")

    def test_no_unit_is_listed_as_unverified(self):
        # What holds a unit is the product its files render: it has no check of its own and needs none.
        self.assertEqual(plan_capabilities(self.root, self.manifest())["unverified_capabilities"], [])


class OrdinaryManifestTests(Project):
    """A manifest without the field: the same capabilities are planned as they always were."""

    def test_the_core_preset_still_leaves_out_what_is_not_required(self):
        plan = plan_capabilities(self.root, self.ordinary())
        self.assertNotIn("product", plan["manifest"])
        self.assertFalse(product_contract.enabled(plan["manifest"]))
        self.assertEqual(plan["selection"]["kept"], ["product"])
        self.assertEqual(plan["excluded"], ["unit-driver", "unit-sea", "unit-shore"])
        self.assertEqual(capabilities.scope_preset_choices(plan["manifest"], "core"),
                         {"locked": [], "excluded": ["unit-driver", "unit-sea", "unit-shore"]})
        everything = plan_capabilities(self.root, self.ordinary(), scope_preset="all")
        self.assertEqual(everything["excluded"], [])
        # A capability with files and no check of its own stays listed for such a manifest.
        self.assertEqual(everything["unverified_capabilities"], ["unit-sea", "unit-shore"])

    def test_an_exclusion_is_still_a_selection(self):
        plan = plan_capabilities(self.root, self.ordinary(), excluded=["unit-shore"])
        self.assertEqual(plan["selection"]["kept"], ["product", "unit-driver", "unit-sea"])

    def test_the_fields_a_product_manifest_may_not_hold_are_still_read(self):
        plan = plan_capabilities(self.root, {**self.ordinary(), "untested_capabilities": "drop"}, scope_preset="all")
        self.assertEqual(plan["manifest"]["untested_capabilities"], "drop")
        with self.assertRaisesRegex(ValueError, "Manifest needs schema_version, name, goal, capabilities and checks"):
            plan_capabilities(self.root, {**self.ordinary(), "products": {}})


SAMPLE = Path(__file__).resolve().parents[1] / "docs" / "examples" / "product_video" / "project"
# The inventory and the measurement of the ordinary manifest below over the tree ``film`` makes, as the code
# before product mode planned them (the same function run with that version of the package): twelve
# characters of the SHA-256 of their JSON.
ORDINARY_INVENTORY, ORDINARY_MEASUREMENT = "a1fa8bb4e5ee", "99f334e4664b"


def film(target):
    """The sample film in a repository of its own, with what a real project has beside its source: a
    header of a suffix no language lists, a build file, a table and a font under a test directory,
    and a file of weights nobody reads."""
    shutil.copytree(SAMPLE, target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "build", "out"))
    (target / "src" / "tables.hx").write_text("static const int table[4] = {1, 2, 3, 4};\n")
    (target / "Makefile").write_text("all:\n\t./render.sh\n")
    (target / "tests" / "data").mkdir(parents=True)
    (target / "tests" / "data" / "font.ttf").write_bytes(bytes(range(256)) * 4)
    (target / "tests" / "data" / "palette.json").write_text('{"sea": [0, 64, 128]}\n')
    (target / "weights.bin").write_bytes(b"\x00\x01\x02" * 100)
    for arguments in (("init", "--quiet", "--initial-branch=main"), ("add", "--all"),
                      ("-c", "user.name=Fixture", "-c", "user.email=fixture@example.test", "commit", "--quiet", "-m",
                       "Original")):
        subprocess.run(["git", *arguments], cwd=target, check=True, capture_output=True)
    return target


def short(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True).encode()).hexdigest()[:12]


def ordinary_film():
    """A manifest with checks over ``film``'s tree, which maps the source the render reads."""
    return {"schema_version": 1, "name": "Film", "goal": "Render the film",
            "capabilities": [{"id": "scenes", "label": "Scenes", "required": True,
                              "paths": ["src/common.h", "src/scene_a.c", "src/scene_b.c"]},
                             {"id": "driver", "label": "Driver", "required": True, "paths": ["render.sh", "tools/score.py"]}],
            "checks": [{"name": "score", "argv": ["python3", "-B", "tools/score.py"], "compare": "output",
                        "capabilities": ["driver"]}]}


class SizeTests(unittest.TestCase):
    """What a product manifest's plan holds and counts: the files its units own, whatever their names."""

    OWNED = ["Makefile", "render.sh", "src/common.h", "src/scene_a.c", "src/scene_b.c", "src/tables.hx",
             "tests/data/palette.json", "tools/score.py"]
    OUTSIDE = [".gitignore", "docs/README.md", "src/unused_backend.c", "tools/preview.py", "weights.bin"]

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.root = film(self.base / "film")

    def manifest(self, **changes):
        made = {"schema_version": 1, "name": "Film", "goal": "Render the film", "checks": [],
                "carry": ["tests/data/font.ttf"],
                "capabilities": [{"id": "product", "label": "The film", "required": True},
                                 {"id": "unit-scenes", "label": "Scenes", "parent": "product",
                                  "paths": ["src/common.h", "src/scene_a.c", "src/scene_b.c", "src/tables.hx"]},
                                 {"id": "unit-driver", "label": "Driver", "parent": "product",
                                  "paths": ["render.sh", "tools/score.py", "Makefile", "tests/data/palette.json"]}],
                "product": copy.deepcopy(BLOCK)}
        made.update(changes)
        return made

    def paths(self, *names):
        made = self.manifest()
        made["capabilities"][1]["paths"] = list(names)
        return made

    def test_a_unit_owns_the_file_its_path_names_and_it_counts_as_source(self):
        plan = plan_capabilities(self.root, self.manifest())
        measured = plan["size_measurement"]
        self.assertEqual(sorted(plan["inventory"]), self.OWNED)
        self.assertEqual(sorted(measured["inventory"]), self.OWNED)
        self.assertEqual({entry["category"] for entry in measured["inventory"].values()}, {"source"})
        for name in ("src/tables.hx", "Makefile", "tests/data/palette.json"):  # no source by any suffix, a test by its place
            self.assertGreater(measured["inventory"][name]["tokens"], 0, name)
            self.assertEqual(plan["inventory"][name]["lines"], measured["inventory"][name]["lines"])
        total = sum(entry["tokens"] for entry in measured["inventory"].values())
        self.assertEqual((measured["source_tokens"], measured["configuration_tokens"], measured["total_tokens"]),
                         (total, 0, total))
        self.assertEqual((measured["edition"], measured["complete"], plan["complete"]), ("product", True, True))
        self.assertEqual(plan["baseline"]["total_tokens"], total)
        files = {node["id"]: node["files"] for node in plan["capabilities"]}
        self.assertEqual(files["unit-scenes"], ["src/common.h", "src/scene_a.c", "src/scene_b.c", "src/tables.hx"])
        self.assertEqual(files["unit-driver"], ["Makefile", "render.sh", "tests/data/palette.json", "tools/score.py"])
        self.assertEqual(plan["selection"]["retained_files"], self.OWNED)
        self.assertEqual(plan["selection"]["total_tokens"], total)
        # A directory names every file below it, a carried one excepted.
        whole = plan_capabilities(self.root, self.paths("src", "tests"))
        below = ["src/common.h", "src/scene_a.c", "src/scene_b.c", "src/tables.hx", "src/unused_backend.c",
                 "tests/data/palette.json"]
        self.assertEqual({node["id"]: node["files"] for node in whole["capabilities"]}["unit-scenes"], below)
        # However the path is written: with a dot before it, with a slash behind it.
        written = plan_capabilities(self.root, self.paths("./src/", "tests/", "./render.sh"))
        self.assertEqual({node["id"]: node["files"] for node in written["capabilities"]}["unit-scenes"],
                         sorted([*below, "render.sh"]))
        # And the tree's top names every file a snapshot lists that is not carried.
        top = self.manifest()
        top["capabilities"] = [top["capabilities"][0], {"id": "unit-all", "label": "All", "parent": "product", "paths": ["."]}]
        self.assertEqual({node["id"]: node["files"] for node in plan_capabilities(self.root, top)["capabilities"]}["unit-all"],
                         sorted([*self.OWNED, *self.OUTSIDE]))

    def test_what_the_manifest_neither_maps_nor_carries_is_outside_the_edition(self):
        plan = plan_capabilities(self.root, self.manifest())
        measured = plan["size_measurement"]
        self.assertEqual({name: entry["category"] for name, entry in measured["excluded_files"].items()},
                         {**{name: "outside" for name in self.OUTSIDE}, "tests/data/font.ttf": "carried"})
        # Unmapped source is no gap of the mapping, and no text of it is "protected configuration".
        self.assertEqual((plan["protected_files"], plan["protected_configuration_files"]), ([], []))
        # A file that is no text refuses nothing where it is outside: no candidate holds it.
        self.assertIsNone(code_size.unmeasured_refusal(measured))
        self.assertIsNone(code_size.unmeasured_files(measured))

    def test_a_carried_file_may_lie_at_a_test_path(self):
        plan = plan_capabilities(self.root, self.manifest())
        self.assertEqual(plan["manifest"]["carry"], ["tests/data/font.ttf"])
        self.assertEqual(capabilities.carried_paths(plan), ["tests/data/font.ttf"])
        with self.assertRaisesRegex(ValueError, "^Manifest carry cannot name a test file"):  # as ever, with checks
            plan_capabilities(self.root, {**ordinary_film(), "carry": ["tests/data/font.ttf"]})

    def test_what_is_carried_is_no_text(self):
        # Text is a unit's and is counted, however large: carried, a scene program would be on neither side of
        # the size and in no author's hands.
        (self.root / "src" / "empty.h").write_text("")
        subprocess.run(["git", "add", "src/empty.h"], cwd=self.root, check=True, capture_output=True)
        subprocess.run(["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.test", "commit", "--quiet",
                        "-m", "An empty header"], cwd=self.root, check=True, capture_output=True)
        for names in (["src/scene_b.c"], ["docs/README.md"], ["tests/data/palette.json"], ["src/empty.h"],
                      ["tools/preview.py"]):
            made = self.manifest()
            made["capabilities"][1]["paths"] = ["src/common.h", "src/scene_a.c"]
            made["capabilities"][2]["paths"] = ["render.sh", "tools/score.py"]
            made["carry"] = ["tests/data/font.ttf", *names]
            with self.subTest(names=names), self.assertRaisesRegex(
                    ValueError, "^Manifest carry names text, which a unit of a product owns and the size counts: "
                                + names[0] + "; a product manifest carries only the files its renders read that are no "
                                "text"):
                plan_capabilities(self.root, made)
        self.assertTrue(code_size.reads_as_text(self.root / "src" / "tables.hx"))
        for name in ("tests/data/font.ttf", "weights.bin", "nowhere.txt"):
            self.assertFalse(code_size.reads_as_text(self.root / name), name)
        # A manifest with checks carries what its host chooses, as before.
        ordinary = plan_capabilities(self.root, {**ordinary_film(), "carry": ["docs/README.md", "src/tables.hx"]})
        self.assertEqual(ordinary["manifest"]["carry"], ["docs/README.md", "src/tables.hx"])

    def test_an_owned_file_that_is_no_text_has_to_be_carried(self):
        plan = plan_capabilities(self.root, self.paths("src/scene_a.c", "weights.bin"))
        self.assertFalse(plan["complete"])
        self.assertEqual(plan["size_measurement"]["excluded_files"]["weights.bin"]["category"], "unmeasured")
        self.assertIn("cannot be measured", code_size.unmeasured_refusal(plan["size_measurement"]))
        self.assertIn("weights.bin", code_size.unmeasured_refusal(plan["size_measurement"]))
        # Measured again as its own record says, such a measurement is itself: the file it could not measure is
        # one a unit owns, and is not taken for a file outside the edition.
        measured = plan["size_measurement"]
        self.assertIn("weights.bin", code_size.owned_files(measured))
        self.assertEqual(code_size.measure_code_size(self.root, carried=code_size.carried_files(measured),
                                                     owned=code_size.owned_files(measured)), measured)
        carried = self.paths("src/scene_a.c")
        carried["carry"].append("weights.bin")
        self.assertTrue(plan_capabilities(self.root, carried)["complete"])

    def test_a_path_that_names_no_file_a_unit_can_own_is_refused(self):
        with self.assertRaisesRegex(ValueError, "^Capability path names no file of the original that a unit of the "
                                                "product can own .*: tests/data/font.ttf$"):
            plan_capabilities(self.root, self.paths("src/scene_a.c", "tests/data/font.ttf"))  # carried, so nobody's
        with self.assertRaisesRegex(ValueError, "^Capability path does not exist in the repository: src/nope.c$"):
            plan_capabilities(self.root, self.paths("src/nope.c"))
        with self.assertRaisesRegex(ValueError, "^Capability paths must remain inside the repository$"):
            plan_capabilities(self.root, self.paths("../film/render.sh"))

    def test_a_file_in_a_directory_no_snapshot_lists_is_refused_in_words_that_are_true_of_it(self):
        # The commit holds it; a snapshot never lists what lies below vendor, build, dist or target.
        (self.root / "vendor").mkdir()
        (self.root / "vendor" / "stb.h").write_text("#define STB 1\n")
        for arguments in (("add", "--force", "vendor/stb.h"),
                          ("-c", "user.name=Fixture", "-c", "user.email=fixture@example.test", "commit", "--quiet", "-m",
                           "Vendored")):
            subprocess.run(["git", *arguments], cwd=self.root, check=True, capture_output=True)
        for path in ("vendor/stb.h", "vendor"):
            with self.subTest(path=path), self.assertRaisesRegex(
                    ValueError, "^Capability path lies in vendor, a directory nanolize never lists, measures or "
                                "rewrites, so no unit of the product can own a file there: leave it out of the paths "
                                ".*: " + path + "$"):
                plan_capabilities(self.root, self.paths("src/scene_a.c", path))
        # Left out of the paths, the manifest plans, and the file is in no measurement, as for every manifest.
        measured = plan_capabilities(self.root, self.manifest())["size_measurement"]
        self.assertNotIn("vendor/stb.h", {**measured["inventory"], **measured["excluded_files"]})

    def test_the_plan_and_its_measurement_are_made_again_as_they_were(self):
        plan = plan_capabilities(self.root, self.manifest())
        measured = plan["size_measurement"]
        self.assertEqual(capabilities.replan(plan), {key: value for key, value in plan.items()
                                                    if key != "operation_contract_digest"})
        self.assertEqual(code_size.owned_files(measured), self.OWNED)
        again = code_size.measure_code_size(self.root, carried=code_size.carried_files(measured),
                                            owned=code_size.owned_files(measured))
        self.assertEqual(again, measured)
        # Measured as an ordinary tree it is another measurement: who measures again has to ask how.
        self.assertNotEqual(code_size.measure_code_size(self.root, carried=code_size.carried_files(measured)), measured)
        from nanolize.capability_verification import _measures_as_planned
        from nanolize.repository import collect_snapshot
        self.assertTrue(_measures_as_planned(self.root, collect_snapshot(self.root), plan))

    def test_a_candidate_is_measured_against_it(self):
        measured = plan_capabilities(self.root, self.manifest())["size_measurement"]
        candidate = self.base / "candidate"
        shutil.copytree(self.root, candidate, ignore=shutil.ignore_patterns(".git"))
        for name in ("src/unused_backend.c", "tools/preview.py", "weights.bin", ".gitignore"):
            (candidate / name).unlink()
        (candidate / "src" / "tables.hx").write_text("static const int table[2] = {1, 2};\n")
        size = code_size.measure_code_size(candidate, original=measured)
        self.assertTrue(size["complete"])
        # The carried font is free while its bytes are the original's; a file from outside the edition that
        # the candidate holds all the same counts, like any file an author adds.
        self.assertEqual(size["excluded_files"]["tests/data/font.ttf"]["category"], "carried")
        self.assertEqual(sorted(size["inventory"]), sorted([*self.OWNED, "docs/README.md"]))
        self.assertLess(size["inventory"]["src/tables.hx"]["tokens"], measured["inventory"]["src/tables.hx"]["tokens"])
        self.assertEqual(size["total_tokens"], sum(entry["tokens"] for entry in size["inventory"].values()))
        self.assertGreater(size["inventory"]["docs/README.md"]["tokens"], 0)
        # What the original's units own is no word about a candidate's files: asked with it, the same answer.
        self.assertEqual(code_size.measure_code_size(candidate, original=measured, owned=["src/tables.hx"]), size)
        (candidate / "tests" / "data" / "font.ttf").write_bytes(b"\x00other")
        self.assertFalse(code_size.measure_code_size(candidate, original=measured)["complete"])  # a changed font

    def test_what_a_measurement_of_this_edition_may_hold(self):
        measured = plan_capabilities(self.root, self.manifest())["size_measurement"]
        code_size.validate_measurement(measured)
        for change in (lambda value: value["excluded_files"]["docs/README.md"].update(category="documentation"),
                       lambda value: value["inventory"]["Makefile"].update(category="configuration"),
                       lambda value: value.update(edition="other")):
            broken = copy.deepcopy(measured)
            change(broken)
            if broken["inventory"]["Makefile"]["category"] == "configuration":
                broken.update(source_tokens=broken["source_tokens"] - broken["inventory"]["Makefile"]["tokens"],
                              configuration_tokens=broken["inventory"]["Makefile"]["tokens"])
            with self.assertRaises(ValueError):
                code_size.validate_measurement(broken)
        # An edition this version does not know is no measurement it can read, also where nothing else gives it
        # away (a tree whose every file is owned or carried).
        whole = copy.deepcopy(measured)
        whole["excluded_files"] = {name: entry for name, entry in whole["excluded_files"].items()
                                   if entry["category"] == "carried"}
        code_size.validate_measurement(whole)
        whole["edition"] = "other"
        with self.assertRaisesRegex(ValueError, "Missing or changed frozen source/configuration token policy"):
            code_size.validate_measurement(whole)
        ordinary = plan_capabilities(self.root, ordinary_film())["size_measurement"]
        self.assertIsNone(code_size.owned_files(ordinary))
        outside = copy.deepcopy(ordinary)
        outside["excluded_files"]["docs/README.md"]["category"] = "outside"
        with self.assertRaisesRegex(ValueError, "Invalid excluded or unmeasured token file"):
            code_size.validate_measurement(outside)  # only a product manifest's measurement leaves a file outside

    def test_a_manifest_with_checks_is_planned_and_measured_as_before(self):
        plan = plan_capabilities(self.root, ordinary_film())
        measured = plan["size_measurement"]
        self.assertNotIn("edition", measured)
        self.assertEqual(sorted(plan["inventory"]), ["render.sh", "src/common.h", "src/scene_a.c", "src/scene_b.c",
                                                     "src/unused_backend.c", "tools/preview.py", "tools/score.py"])
        self.assertEqual(plan["protected_files"], ["src/unused_backend.c", "tools/preview.py"])
        self.assertEqual(measured["inventory"]["src/tables.hx"]["category"], "configuration")
        self.assertEqual(measured["excluded_files"]["Makefile"]["category"], "launcher_configuration")
        self.assertEqual(measured["excluded_files"]["tests/data/palette.json"]["category"], "test")
        self.assertEqual(measured["excluded_files"]["weights.bin"]["category"], "unmeasured")
        self.assertEqual((short(plan["inventory"]), short(measured)), (ORDINARY_INVENTORY, ORDINARY_MEASUREMENT))
        with self.assertRaisesRegex(ValueError, "^Capability path matches no production source: src/tables.hx$"):
            made = ordinary_film()
            made["capabilities"][0]["paths"].append("src/tables.hx")
            plan_capabilities(self.root, made)


if __name__ == "__main__":
    unittest.main()
