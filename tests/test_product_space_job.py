# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The hidden values of a product's space in a job: drawn at the freeze, compared before a delivery.

A job of the sample film whose block declares a space over the film's width. The capture renders
two widths no declared command renders, beside the declared commands, and the contract keeps a
commitment and their references apart from its commands, with no value, no path and no picture
size anywhere a reader of the contract, the bundle or a comparison looks. The sealed original is
identical at them; a candidate that renders the declared widths as the original does and every
other width otherwise is identical at every declared command and different at the hidden values,
and so is its comparison; where the job's secret no longer opens the commitment the hidden
values are not compared, which is no failure of the candidate. A block without a space is
captured and compared as before. The tests render the sample and skip themselves where it
cannot be rendered.
"""
import json
import re
from unittest.mock import patch

import product_sample as sample
import test_product_compare as compare_tests
from nanolize import product_runs, product_space, product_tolerance, product_video
from nanolize.job_tools import invoke, product

FILM, SMALL = compare_tests.FILM, compare_tests.SMALL
# The declared widths are rendered as they were; every other width with its two scenes changing places.
ONLY_DECLARED = ("scene a 0\nscene b 24\n",
                 'if [ "$W" = 32 ] || [ "$W" = 64 ]; then scene a 0; scene b 24; else scene a 24; scene b 0; fi\n')


# The declared widths are rendered; at every other width the render says its command line and fails.
FAILS_ELSEWHERE = ("W=${1:-64}; H=$((W / 2))\n",
                   'W=${1:-64}; H=$((W / 2))\n'
                   'if [ "$W" != 32 ] && [ "$W" != 64 ]; then echo "render.sh: no film of width $W" >&2; exit 3; fi\n')


# The render says which films it finds in out/ before it makes anything, and fails: what a failed run of a
# declared command printed is kept, so the test reads what the candidate's own code saw in its tree.
SAYS_WHAT_IS_LEFT = ("mkdir -p build out\n",
                     'mkdir -p build out\necho "LEFT $(ls out | tr \'\\n\' \' \')" >&2\nexit 7\n')


def block(**space):
    """The sample's block with a space over the width: 16, 24, ..., 128 (32 and 64 are the declared commands',
    thirteen are left for the draw)."""
    made = json.loads(sample.PRODUCT.read_text())
    made["space"] = {"argv": ["./render.sh", "{value}"], "outputs": ["out/film-{value}.mp4"],
                     "range": {"from": 16, "to": 128, "step": 8}, "cpus": 1, "timeout": 120, **space}
    if "values" in space:
        del made["space"]["range"]
    return made


class Space(compare_tests.Sealed):
    def drawn(self, config, directory):
        return product_space.draw(config["product"], product_space.secret(directory))

    def tells(self, config, directory, value):
        """What ``value`` (anything that is written down for others) gives away of the job's draw: a path of
        a hidden command, or the picture's size, which is the width. (A drawn width as a bare number is not
        asked for: the film has 48 frames, and 48 is a width of the space.)"""
        text = json.dumps(value)
        found = [item for item in product_space.named(text, config["product"], self.drawn(config, directory)) if "/" in item]
        return found + [size for size in ("%dx%d" % (width, width // 2) for width in self.drawn(config, directory))
                        if size in text]


class CaptureTests(Space):
    def test_the_capture_renders_the_drawn_values_and_the_contract_keeps_them_apart_and_untold(self):
        config, directory, captured = self.frozen(block())
        self.assertEqual({key: captured[key] for key in ("outcome", "match", "commands", "renders", "hidden")},
                         {"outcome": "captured", "match": "exact", "commands": 2, "renders": 2, "hidden": 2})
        drawn = self.drawn(config, directory)
        self.assertEqual(len(drawn), 2)
        self.assertFalse({32, 64} & set(drawn))
        sealed = product.contract(directory)
        # The contract's commands are the declared ones, as for a block without a space.
        self.assertEqual(sorted(sealed["commands"]), ["film", "film-small"])
        self.assertEqual(sealed["block"], config["product"])
        hidden = sealed["hidden"]
        self.assertEqual(set(hidden), {"space", "commands"})
        self.assertEqual(hidden["space"], product_space.sealed(config["product"], drawn, product_space.secret(directory)))
        self.assertEqual(sorted(hidden["commands"]), ["hidden-1", "hidden-2"])
        for name, value in zip(("hidden-1", "hidden-2"), drawn):
            reference = hidden["commands"][name]["reference"]
            self.assertEqual(set(reference), {"renders", "outputs"})
            self.assertEqual(reference["renders"], 2)
            (output,) = reference["outputs"]
            self.assertEqual(set(output), {"digest", "sha256"})  # the film's fingerprint, and the bytes of its kept files
            # It is the fingerprint of the film the original renders at that width, kept on the verifier's side.
            kept = product.fingerprints(directory, name, 1)
            self.assertEqual(output["digest"], kept["outputs"]["out/film-%d.mp4" % value]["digest"])
            self.assertTrue((directory / "product" / "reference" / name / "1" / "out" / ("film-%d.mp4" % value)).is_file())
        # Nothing that is written down for others names a drawn value: the contract, the capture's answer, its
        # artifact, the job's events.
        for told in (sealed, captured, json.loads((directory / "public.json").read_text()),
                     json.loads((directory / "operations.jsonl").read_text().splitlines()[-1])):
            self.assertEqual(self.tells(config, directory, told), [])
        # The secret is the job's own and for its account alone.
        self.assertEqual((directory / "product" / "space-secret").stat().st_mode & 0o777, 0o600)
        # The seal binds the references of the hidden values too, and the bundle states none of them.
        self.assertEqual(invoke(config, "seal_contract")["outcome"], "done")
        bound = [path.relative_to(directory).as_posix() for path in product.sealed_files(directory)]
        self.assertIn("product/reference/hidden-1/1/fingerprints.json", bound)
        bundle = json.loads((directory / "verification-bundle.json").read_text())
        self.assertEqual(self.tells(config, directory, bundle), [])
        # It says that the job is held to hidden values, how many, and the commitment: no reference of one.
        self.assertEqual(bundle["product"]["hidden"], hidden["space"])
        self.assertEqual(set(bundle["product"]["hidden"]), {"samples", "commitment"})
        self.assertEqual(sorted(bundle["product"]["commands"]), ["film", "film-small"])
        self.assertNotIn("hidden-1", json.dumps(bundle))

    def test_a_value_the_original_does_not_render_is_named_to_the_owner_and_the_next_capture_draws_anew(self):
        # Words, of which the sample's render takes none for a width: whatever is drawn, the original fails there.
        made = block(values=["w%d" % number for number in range(8)])
        first, second = "5a" * 32, "c3" * 32
        secrets = iter([first, second])
        with patch.object(product_space, "new_secret", side_effect=lambda: next(secrets)):
            config, directory, captured = self.frozen(made)
            self.assertEqual((captured["outcome"], captured["commands"], captured["referenced"]), ("failed", 2, 0))
            sealed = product.contract(directory)
            self.assertIsNone(sealed["match"])

            def named():
                found = product.contract(directory)["found"]
                return [(problem["command"], problem["status"], problem.get("value")) for problem in found
                        if str(problem.get("command", "")).startswith("hidden-")]

            # The owner reads which values of the space the original did not render ...
            drew = product_space.draw(config["product"], first)
            self.assertEqual(named(), [("hidden-1", "failed", drew[0]), ("hidden-2", "failed", drew[1])])
            # ... and the job forgets its secret with that: its next capture draws anew.
            self.assertFalse((directory / "product" / "space-secret").exists())
            self.assertEqual(invoke(config, "seal_contract")["outcome"], "blocked")
            self.assertEqual(invoke(config, "capture_product_reference")["outcome"], "failed")
            anew = product_space.draw(config["product"], second)
            self.assertNotEqual(anew, drew)
            self.assertEqual(named(), [("hidden-1", "failed", anew[0]), ("hidden-2", "failed", anew[1])])
            self.assertFalse((directory / "product" / "space-secret").exists())

    def test_a_hidden_film_the_original_renders_two_ways_is_named_with_its_value_and_the_draw_is_forgotten(self):
        real = product_runs.send

        def uneven(root, block, renders, deadline, **more):
            """The second render of the original, with one frame less in the full film and in a hidden one."""
            answer = real(root, block, renders, deadline, **more)
            if renders[0]["name"] == "2":
                for name in ("film", "hidden-1"):
                    (found,) = answer["renders"]["2"]["commands"][name]["outputs"].values()
                    stream = next(stream for stream in found["streams"] if stream.get("type") == "video")
                    found["units"][str(stream["index"])].pop()
                    stream["units"] -= 1
                    found["digest"] = product_video.digest(found)
            return answer

        key = "5a" * 32
        with patch.object(product_runs, "send", side_effect=uneven), \
                patch.object(product_space, "new_secret", return_value=key):
            config, directory, captured = self.frozen(block())
        self.assertEqual((captured["outcome"], captured["problems"]), ("failed", ["product_not_reproducible"]))
        sealed = product.contract(directory)
        found = {problem["command"]: problem for problem in sealed["found"]}
        self.assertEqual(sorted(found), ["film", "hidden-1"])
        self.assertEqual(found["film"], {"command": "film", "status": "product_not_reproducible", "path": FILM})
        value = product_space.draw(config["product"], key)[0]
        self.assertEqual(found["hidden-1"], {"command": "hidden-1", "status": "product_not_reproducible",
                                             "path": "out/film-%d.mp4" % value, "value": value})
        self.assertFalse((directory / "product" / "space-secret").exists())
        # A capture that gives a reference keeps the job's secret: the job is held to that draw.
        again = invoke(config, "capture_product_reference")
        self.assertEqual((again["outcome"], again["hidden"]), ("captured", 2))
        self.assertTrue((directory / "product" / "space-secret").is_file())

    def test_what_only_a_hidden_render_reads_joins_the_need_set(self):
        # The original reads its README at every width but the declared ones.
        self.edit("render.sh", "W=${1:-64}; H=$((W / 2))\n",
                  'W=${1:-64}; H=$((W / 2))\nif [ "$W" != 32 ] && [ "$W" != 64 ]; then cat docs/README.md > /dev/null; fi\n')
        config, directory, captured = self.frozen(block())
        self.assertEqual((captured["outcome"], captured["hidden"]), ("captured", 2))
        self.assertIn("docs/README.md", product.contract(directory)["need"])
        if captured["need_from"] == "trace":  # where nothing is traced the need set is every tracked file
            plain, elsewhere, _ = self.frozen()
            self.assertNotIn("docs/README.md", product.contract(elsewhere)["need"])

    def test_a_block_without_a_space_is_captured_as_before(self):
        config, directory, captured = self.frozen()
        self.assertEqual(captured["outcome"], "captured")
        self.assertNotIn("hidden", captured)
        self.assertNotIn("hidden", product.contract(directory))
        self.assertFalse((directory / "product" / "space-secret").exists())
        self.assertEqual(invoke(config, "seal_contract")["outcome"], "done")
        self.assertNotIn("hidden", json.loads((directory / "verification-bundle.json").read_text())["product"])


class CompareTests(Space):
    def test_the_full_comparison_holds_the_candidate_to_the_hidden_values_and_says_how_they_ended_and_no_more(self):
        config, directory = self.sealed(block())
        found = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual((found["outcome"], found["match"]), ("identical", "exact"))
        self.assertEqual([(row["id"], row["tier"], row["status"], row["bytes_equal"]) for row in found["commands"]],
                         [("film", "full", "identical", True), ("hidden-1", "hidden", "identical", True),
                          ("hidden-2", "hidden", "identical", True)])
        observed = self.observation(config, found["artifact"])
        self.assertEqual(product_space.counted(observed["commands"]), {"hidden": 2, "identical": 2})
        for row in observed["commands"][1:]:
            self.assertLessEqual(set(row), set(product_space.ROW))
        self.assertEqual(self.tells(config, directory, [found, observed]), [])
        # The quick comparison and a comparison of named commands are of the declared commands alone.
        self.assertEqual([row["id"] for row in invoke(config, "compare_product")["commands"]], ["film-small"])
        self.assertEqual([row["id"] for row in invoke(config, "compare_product", {"commands": ["film"]})["commands"]], ["film"])
        self.assertEqual(invoke(config, "compare_product", {"commands": ["hidden-1"]})["reason"],
                         "The product has no command hidden-1")

    def test_a_comparison_of_the_declared_commands_alone_renders_no_hidden_value_and_decides_no_delivery(self):
        config, directory = self.sealed(block())
        invoke(config, "test_product_candidate", {"files": self.changed("render.sh", *ONLY_DECLARED)})
        # What the order asks between the layers of its work: every command an author read, and nothing else.
        found = invoke(config, "compare_product", {"tier": "full", "hidden": False})
        self.assertEqual((found["outcome"], [(row["id"], row["tier"], row["status"]) for row in found["commands"]]),
                         ("identical", [("film", "full", "identical")]))
        observed = self.observation(config, found["artifact"])
        self.assertEqual(product_space.counted(observed["commands"]), {"hidden": 0})
        self.assertEqual(product_space.differing(observed["commands"]), 0)
        # It is no evidence of a delivery: acceptance asks for a row of every hidden command.
        invoke(config, "compare_product")
        report = invoke(config, "evaluate_acceptance", {"profile": "behavior"})
        self.assertEqual((report["outcome"], report["gaps"]), ("incomplete", ["product_not_compared"]))
        self.assertEqual(report["details"]["product_not_compared"]["commands"], ["hidden-1", "hidden-2"])
        # Asked for them, or asked nothing, the comparison holds the candidate to the hidden values.
        for asked in ({"tier": "full", "hidden": True}, {"tier": "full"}):
            with_them = invoke(config, "compare_product", asked)
            self.assertEqual([(row["id"], row["status"]) for row in with_them["commands"]],
                             [("film", "identical"), ("hidden-1", "different"), ("hidden-2", "different")])
        self.assertEqual(product_space.differing(self.observation(config, with_them["artifact"])["commands"]), 2)

    def test_a_candidate_that_is_right_only_at_the_declared_sizes_is_different_at_the_hidden_ones(self):
        config, directory = self.sealed(block())
        invoke(config, "test_product_candidate", {"files": self.changed("render.sh", *ONLY_DECLARED)})
        # Every declared command renders the original's film ...
        self.assertEqual(invoke(config, "compare_product")["outcome"], "identical")
        both = invoke(config, "compare_product", {"commands": ["film-small", "film"]})
        self.assertEqual([(row["id"], row["status"]) for row in both["commands"]],
                         [("film-small", "identical"), ("film", "identical")])
        # ... and the comparison that decides a delivery is different, at the values no author saw.
        found = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual(found["outcome"], "different")
        self.assertEqual([(row["id"], row["status"]) for row in found["commands"]],
                         [("film", "identical"), ("hidden-1", "different"), ("hidden-2", "different")])
        for row in found["commands"][1:]:
            self.assertEqual((row["first"], row["frames_differing"], row["segments"]), (0, 2 * sample.SCENE, []))
        observed = self.observation(config, found["artifact"])
        self.assertEqual(product_space.counted(observed["commands"]), {"hidden": 2, "different": 2})
        difference = observed["commands"][1]["difference"]
        self.assertEqual(set(difference), {"equal", "structure", "streams", "segments", "magnitude"})
        self.assertEqual((difference["equal"], difference["structure"], difference["segments"]), (False, 0, []))
        self.assertTrue(all("output" not in stream for stream in difference["streams"]))
        self.assertEqual(self.tells(config, directory, [found, observed]), [])
        self.assertIsNone(re.search(r"[0-9a-f]{64}", json.dumps(found)))
        self.assertNotIn("hidden-1", observed["tails"])
        self.assertEqual(json.loads((directory / "public.json").read_text())["events"][-1]["codes"], ["product_different"])

    def test_what_a_hidden_run_printed_is_not_kept(self):
        config, directory = self.sealed(block())
        invoke(config, "test_product_candidate", {"files": self.changed("render.sh", *FAILS_ELSEWHERE)})
        found = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual([(row["id"], row["status"]) for row in found["commands"]],
                         [("film", "identical"), ("hidden-1", "failed"), ("hidden-2", "failed")])
        self.assertEqual(found["outcome"], "different")  # a render that fails is the candidate's
        observed = self.observation(config, found["artifact"])
        # The run printed its width; what a declared command's failed run printed is the owner's to read, this is not.
        self.assertEqual([name for name in observed["tails"] if name.startswith("hidden-")], [])
        widths = ["width %d" % value for value in self.drawn(config, directory)]
        self.assertEqual([width for width in widths if width in json.dumps([found, observed])], [])
        self.assertEqual(self.tells(config, directory, [found, observed]), [])

    def test_where_the_secret_no_longer_opens_the_commitment_the_hidden_values_are_not_compared(self):
        config, directory = self.sealed(block())
        secret = directory / "product" / "space-secret"
        kept = secret.read_text()
        unopened = [("film", "identical", None), ("hidden-1", "not_compared", "space_changed"),
                    ("hidden-2", "not_compared", "space_changed")]
        secret.unlink()
        for _ in range(2):  # and no later comparison of the job mends it: no secret is made after the freeze
            found = invoke(config, "compare_product", {"tier": "full"})
            self.assertEqual([(row["id"], row["status"], row.get("reason")) for row in found["commands"]], unopened)
            self.assertEqual(found["outcome"], "not_compared")  # nothing is said of the candidate at them
            self.assertFalse(secret.exists())
        self.assertIn("space_changed", product.NOT_COMPARED)
        # A file there that is no secret, or another job's secret, opens as little.
        for other in ("not a secret\n", product_space.new_secret() + "\n"):
            secret.write_text(other)
            found = invoke(config, "compare_product", {"tier": "full"})
            self.assertEqual([(row["id"], row["status"], row.get("reason")) for row in found["commands"]], unopened)
            self.assertEqual(secret.read_text(), other)
        # The job's own secret back: the hidden values are compared again.
        secret.write_text(kept)
        self.assertEqual([row["status"] for row in invoke(config, "compare_product", {"tier": "full"})["commands"]],
                         ["identical"] * 3)


class NoProbeTests(Space):
    """A block that declares no probe is compared at the delivered tier while the work goes on."""

    def test_its_declared_commands_are_compared_while_it_works_and_the_hidden_values_for_the_delivery(self):
        made = block()
        for command in made["commands"]:
            command["tier"] = "full"
        config, directory = self.sealed(made)
        invoke(config, "test_product_candidate", {"files": self.changed("render.sh", *ONLY_DECLARED)})
        self.assertEqual([row["id"] for row in invoke(config, "compare_product")["commands"]], ["film-small"])
        # Between the layers: every declared command, and the candidate is rendered at no drawn value.
        layer = invoke(config, "compare_product", {"tier": "full", "hidden": False})
        self.assertEqual((layer["outcome"], [(row["id"], row["status"]) for row in layer["commands"]]),
                         ("identical", [("film-small", "identical"), ("film", "identical")]))
        # Named commands are compared without the hidden ones, at the delivered tier too.
        named = invoke(config, "compare_product", {"tier": "full", "commands": ["film"]})
        self.assertEqual([row["id"] for row in named["commands"]], ["film"])
        # The delivery's comparison holds it to them.
        final = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual((final["outcome"], [(row["id"], row["status"]) for row in final["commands"]]),
                         ("different", [("film-small", "identical"), ("film", "identical"), ("hidden-1", "different"),
                                        ("hidden-2", "different")]))
        observed = self.observation(config, final["artifact"])
        self.assertEqual(product_space.differing(observed["commands"]), 2)
        self.assertEqual(self.tells(config, directory, [layer, named, final, observed]), [])


class ToleranceTests(Space):
    """A job whose original does not render one film twice holds its hidden values as it holds its commands."""

    def test_the_hidden_values_are_held_within_the_originals_own_differences_and_its_figures_leave_them_out(self):
        self.noisy()
        config, directory = self.sealed(block())
        sealed = product.contract(directory)
        self.assertEqual(sealed["match"], "tolerance")
        # A hidden reference keeps what a candidate's output is held to: every render's digest and the envelope's.
        for found in sealed["hidden"]["commands"].values():
            self.assertEqual(found["reference"]["renders"], 3)
            (output,) = found["reference"]["outputs"]
            self.assertEqual(set(output), {"digest", "digests", "envelope_sha256", "sha256"})
            self.assertEqual((len(output["digests"]), len(output["sha256"])), (3, 3))
        # The figures of the original's own differences are of the declared commands alone: with the hidden
        # renders in them, their count of frames would say how long the film of a drawn value is.
        frames = 0
        for name in ("film-small", "film"):
            kept = product.fingerprints(directory, name, 1)
            frames += sum(product._units_of(found, "video") for found in (*kept["outputs"].values(), *kept["intermediates"].values()))
        self.assertEqual((sealed["jitter"]["renders"], sealed["jitter"]["frames"]), (3, frames))
        bundle = json.loads((directory / "verification-bundle.json").read_text())
        self.assertEqual(bundle["product"]["jitter"], sealed["jitter"])
        self.assertEqual(self.tells(config, directory, [sealed, bundle]), [])
        # A hidden value's film is judged as a command's is: against its own three kept renders and their envelope.
        # (Whether an honest render lies within is the measure's to say, and is no matter of this test: the
        # verdict is given here, for every film and then for the declared one alone.)
        real, asked = product_tolerance.judge, []

        def judge(envelope, reference_paths, candidate, tools=None, **more):
            asked.append([str(path) for path in reference_paths])
            if given == "declared" and "/reference/hidden-" in asked[-1][0]:
                return real(envelope, reference_paths, candidate, tools, **more)  # the measure itself
            return {"within": True, "frames_outside": [], "worst": {"frame": 0}, "exact_frames_differ": []}

        with patch.object(product_tolerance, "judge", side_effect=judge):
            given = "every"
            found = invoke(config, "compare_product", {"tier": "full"})
            self.assertEqual([(row["id"], row["status"]) for row in found["commands"]],
                             [("film", "within_tolerance"), ("hidden-1", "within_tolerance"), ("hidden-2", "within_tolerance")])
            judged = {paths[0].split("/reference/")[1].split("/")[0]: paths for paths in asked}
            self.assertEqual(sorted(judged), ["film", "hidden-1", "hidden-2"])
            for name in ("hidden-1", "hidden-2"):
                self.assertEqual([path.split("/reference/")[1].split("/")[:2] for path in judged[name]],
                                 [[name, "1"], [name, "2"], [name, "3"]])
            # A candidate that is right only at the declared sizes is outside at the hidden ones, by the measure.
            invoke(config, "test_product_candidate", {"files": self.changed("render.sh", *ONLY_DECLARED)})
            given = "declared"
            other = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual([(row["id"], row["status"]) for row in other["commands"]],
                         [("film", "within_tolerance"), ("hidden-1", "different"), ("hidden-2", "different")])
        observed = self.observation(config, other["artifact"])
        self.assertEqual(self.tells(config, directory, [found, other, observed]), [])


class CleaningTests(Space):
    """What is taken out of a candidate's tree before a render, and what is written down of that, is the same
    whatever the job drew: the paths the DECLARED commands' exports created, which every reader of the block
    can say. A candidate that holds a file at every path a value of the space would write learns nothing from
    which of them are gone."""

    def test_a_candidate_with_a_file_at_every_path_of_the_space_finds_the_declared_films_gone_and_no_other(self):
        config, directory = self.sealed(block())
        widths = list(product_space.values(config["product"]["space"]))
        drawn = self.drawn(config, directory)
        declared = ["out/film-32.mp4", "out/film-64.mp4"]  # the block's own commands write them
        # What a candidate's tree is cleaned by holds no path of a hidden command, in the shape of a job without a space.
        tree = json.loads((directory / "product" / "reference" / "tree.json").read_text())
        self.assertEqual(sorted(tree), ["compiled", "products"])
        self.assertEqual([path for path in tree["products"] if path.startswith("out/film-")], declared)
        planted = {"out/film-%d.mp4" % width: "the film of width %d\n" % width for width in widths}
        invoke(config, "test_product_candidate", {"files": {
            **planted, ".gitignore": "build/\n", **self.changed("render.sh", *SAYS_WHAT_IS_LEFT)}})
        expected_left = ["LEFT", *sorted("film-%d.mp4" % width for width in widths if width not in (32, 64))]
        removed = [{"path": path, "reason": "at_a_path_the_build_creates"} for path in declared]

        def left(observed, name):
            return next(line for line in observed["tails"][name]["stderr"].splitlines() if line.startswith("LEFT")).split()

        # The quick comparison: the candidate's own render finds every file it planted but the two the declared
        # commands write, and the build's record names those two. Both follow from the block alone.
        found = invoke(config, "compare_product")
        self.assertEqual([(row["id"], row["status"]) for row in found["commands"]], [("film-small", "failed")])
        observed = self.observation(config, found["artifact"])
        self.assertEqual(left(observed, "film-small"), expected_left)
        self.assertEqual((observed["build"]["products_removed"], observed["build"]["products_removed_files"]), (2, removed))
        for value in drawn:  # the drawn values' files are among those it still holds
            self.assertIn("film-%d.mp4" % value, left(observed, "film-small"))
        # The comparison a delivery is decided by renders the hidden values too: the same is taken out and named.
        full = invoke(config, "compare_product", {"tier": "full"})
        self.assertEqual([(row["id"], row["status"]) for row in full["commands"]],
                         [("film", "failed"), ("hidden-1", "failed"), ("hidden-2", "failed")])
        whole = self.observation(config, full["artifact"])
        self.assertEqual(left(whole, "film"), expected_left)
        self.assertEqual((whole["build"]["products_removed"], whole["build"]["products_removed_files"]), (2, removed))
        self.assertEqual(sorted(whole["tails"]), ["film"])
        # Nothing that is written down outside the job's product directory names a path of a hidden command.
        saved = [json.loads(path.read_text()) for path in sorted(directory.glob("attempts/*/product.json"))]
        self.assertEqual(len(saved), 1)
        self.assertEqual(self.tells(config, directory, [found, observed, full, whole, saved]), [])


class AcceptanceTests(Space):
    """What a delivery is decided by: every command the job holds its candidates to, the hidden ones too."""

    def accepted(self, config):
        invoke(config, "compare_product", {"tier": "full"})
        invoke(config, "compare_product")
        return invoke(config, "evaluate_acceptance", {"profile": "behavior"})

    def test_a_candidate_that_differs_at_a_hidden_value_alone_is_not_accepted(self):
        config, directory = self.sealed(block())
        good = self.accepted(config)
        self.assertEqual((good["outcome"], good["gaps"]), ("passed", []))
        self.assertEqual([(row["id"], row["tier"], row["status"]) for row in good["product"]["commands"]],
                         [("film-small", "probe", "identical"), ("film", "full", "identical"),
                          ("hidden-1", "hidden", "identical"), ("hidden-2", "hidden", "identical")])
        invoke(config, "test_product_candidate", {"files": self.changed("render.sh", *ONLY_DECLARED)})
        bad = self.accepted(config)
        # Every command an author read renders the original's film, and the candidate is refused all the same.
        self.assertEqual([(row["id"], row["status"]) for row in bad["product"]["commands"]],
                         [("film-small", "identical"), ("film", "identical"), ("hidden-1", "different"),
                          ("hidden-2", "different")])
        self.assertEqual((bad["outcome"], bad["gaps"], bad["failed"]), ("incomplete", ["product_not_identical"], True))
        self.assertEqual(bad["details"]["product_not_identical"]["commands"], {"different": ["hidden-1", "hidden-2"]})
        self.assertEqual(self.tells(config, directory, [good, bad]), [])


if __name__ == "__main__":
    import unittest
    unittest.main()
