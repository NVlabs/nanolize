# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What the authors of a product job read, by what the job holds its film to.

A job that compares exactly (also where its owner asked for the pictures and the freeze found it
cannot) tells its authors what it told them before there was another way to compare, byte for byte:
the digests below are those of the prompts and of the entries as the commit before this change made
them. A job that compares visually (the pictures its encoder reads, within fixed bounds) tells them
what the pictures are held to, what an exact comparison forbids and such a job allows, what stays as
it is all the same, how to measure two of their own renders, and in the feedback the bounds, what
the candidate uses of them already and, for a repair, what every figure reads.
"""
import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import product_sample
import test_product_authoring as jobs
from nanolize import execution, product_contract, product_result, product_visual, prompts, rewrite
from nanolize.job_tools import ledger, product_steps
from nanolize.strategies import product as order

WHERE = ("/workspace", "/workspace/.nanolize-rewrite/contract.json")
MORE = dict(product=True, python="/python", feedback_path="/workspace/.nanolize-rewrite/feedback.json")
SPACE = {"argv": ["./render.sh", "{value}"], "outputs": ["out/film-{value}.mp4"], "range": {"from": 32, "to": 126, "step": 8}}
FIGURES = [name for name, _ in product_result.VISUAL]
# The digests (SHA-256 of the UTF-8 text) of what an exact job's author read at the commit before the visual
# texts were added: the whole prompt in four settings, the contract's instructions, and every entry.
# (With what the layer of repeated passages says since in the task, the rules and the feedback's note, and its
# own entry: the digests were taken on that layer's tree without the visual texts, and are these.)
# And author.product.feedback has the slot ``unrun`` where its sentences on what the job counted stood: those are
# the entry author.product.feedback.unrun, which the note of a job that compares visually takes too. The note an
# exact job's author reads, the entry with that text in its place, is pinned whole in
# tests/test_product_coverage_step.py (NoteTests): it is what the entry was as one text.
# And since every product author is told that other authors render on the machine, to run one render at a time
# and to stop only what it started (author.product.running, tests/test_product_memory.py TextTests), the four
# prompts and that entry are those texts with that one paragraph of five sentences added and no other line
# changed: the digests were taken again on the tree that added it.
# And since every product author is told what to keep where the changes of a layer meet (with where the merging
# of copies ends, that the copy of a function that is safe to take out is one inside the unit, and what a call
# for a group of repeated passages is told of it), whose the recorded commands are, and how a failed command
# ended and what its lines in a repair's feedback are (author.product.task with what an implement and a repair
# call are for, author.product.fidelity, author.product.running, author.product.feedback.passages,
# author.product.feedback.difference), the four prompts, the contract's instructions and those five entries are
# those texts with words put in and none taken out or changed: tests/test_product_authors_told.py (TextTests)
# takes the added words out of each and finds the digest it had before. The digests were taken again on the tree
# that added them, and are these.
# And since every product author is told the command that runs the recorded steps and says how each ended
# (author.product.running: one paragraph of six sentences, with the slot ``replay`` for the command's line;
# tests/test_product_replay.py TextTests), the four prompts and that entry are those texts with that paragraph
# added and no other line changed (the same test of tests/test_product_authors_told.py takes it out again): the
# digests of those five were taken again on the tree that added it.
EXACT = {
    "prompt": "ca7ce05c1d04a4330bb3b8d2d5844eb7c4f4e6fb8215df43b053d2cdb9861334",
    "prompt_without_feedback": "62f5a6c776dbdee31fedcc80b276872ab77fbd7cc4dbb005f1e05b1a5f8aeb06",
    "prompt_beside": "24baf71b360548b0852bb14405cb4a6eb54e062344e50a61b3e7e774b00c4dcd",
    "prompt_with_space": "5327860120757a6798bf116cb6db0c61e33c83f103cdff116b24ec9356364e92",
    "instructions": "8182ba422fea6f8f5c876a520de30171ade2ad2e14d471311c91e4e9579d886d",
}
ENTRIES = {
    "author.product.conduct": "7d2007e38468da5c0e4c48abcdfe8d578d266230cd2b4c11017b3037c3779df0",
    "author.product.feedback": "a766f731372514052414d80f77fb4aa4c114172c412ceb305a121473bc7def59",
    "author.product.feedback.difference": "0e7654a5d44b5ac7f905e9745b08a8fff521ab274d8273b03a8a8df3fa068f3a",
    "author.product.feedback.passages": "72d82cffa085376a8c69ed62c6a4ea566b3fe541f89d96fbfaf5b267f2c683bc",
    "author.product.feedback.unrun": "d35c897267f4358b854febf10b05b8f5921281c2d8875b8df66867edd834d34d",
    "author.product.fidelity": "99a2e0e1e1fa51b61af7422104ca6e0d77944ae787f0f8395da5b72c2e2db9bd",
    "author.product.limitation": "3a8c74f0ee2b68c6a99c296c03002b545827d53887ebd0adc5a98739eeeca4ab",
    "author.product.prompt": "69fae438c7afbf47298e48ba326a509b4b91107593f1acd4855170fc50d46c66",
    "author.product.rules": "c8647896097eaec1920afe7d385bd23085f6186d7790d6109c264210e8934386",
    "author.product.running": "1e9761e620e451c2d6d9166958df30e2decb36a8f421c8539bdd751a61863ea2",
    "author.product.size": "691e4305ecead760743f6e7781751c5839e9e98a983dd8f0961d3c3ba8934f7d",
    "author.product.space": "7843e3ed05383546ac06bb92c778110e150b1dc0da99fccdc71e713c64edfecb",
    "author.product.space.range": "7c269d36d515dd1d7a0a4d9f518db627a22d4884f258fc61d7cc77e84b98cae1",
    "author.product.space.values": "2f00a4913ceb067b8b17ba81561cdbd009da608a033250c0f403bd11ebf6906d",
    "author.product.task": "c1b19e9833b0e5e5d43150a13dbdf9350467965960e9a9563c03bf7526490831",
}
# The entries of ENTRIES that are a template: the sentences both an exact and a visual job read, with a slot for what
# differs between them. Each slot's part of an exact job is an entry named after the slot; a visual job's is that
# name with ".visual". An entry of ENTRIES that is a template is pinned as it reads with the exact job's parts in
# those slots (whole): the digest it had before there were parts.
PARTS = {
    "author.product.prompt": ("aim",),
    "author.product.task": ("held", "roles", "budget"),
    "author.product.running": ("compare", "left"),
    "author.product.feedback": ("match",),
    "author.product.feedback.difference": ("compared", "correct"),
}
EXACT_PARTS = tuple(key + "." + slot for key, slots in PARTS.items() for slot in slots)
VISUAL_ENTRIES = (*(name + ".visual" for name in EXACT_PARTS), "author.product.fidelity.visual",
                  "author.product.fidelity.settled")


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def whole(key):
    """The entry ``key`` as an exact job reads it, its other slots as they stand in the catalog: a template (PARTS)
    with the exact job's part in each slot that differs by the way the job compares."""
    entry = prompts.entries()[key]
    if key not in PARTS:
        return entry["text"]
    values = {slot: "${" + slot + "}" for slot in entry["slots"]}
    values.update({slot: prompts.text(key + "." + slot) for slot in PARTS[key]})
    return prompts.render(key, **values)


def limits(wider=None):
    """The limits of one output as a freeze seals them: each figure's bound, the version's, and the original's own."""
    fixed = {"largest_block": 2.0, "mean_block": 0.5, "mean_pixel": 1.0, "far_pixels": 0.5, "flicker": 2.0}
    return {name: {"bound": (wider or {}).get(name, bound), "fixed": bound, "own": None} for name, bound in fixed.items()}


def sealed(**commands):
    """A sealed contract of a job that compares visually; ``commands``: {id: {output: its limits}}."""
    return {"match": "visual", "acceptance": product_contract.seal_acceptance("visual", "visual", bounds=1, at="pictures"),
            "commands": {name: {"digest": "f" * 64, "reference": {"visual": {
                path: {"pictures": 48, "sha256": "9" * 64, "limits": found} for path, found in outputs.items()}}}
                for name, outputs in commands.items()}}


class ExactTests(unittest.TestCase):
    def test_an_exact_job_s_author_reads_byte_for_byte_what_it_read_before_there_were_visual_texts(self):
        found = {
            "prompt": rewrite.author_prompt(*WHERE, **MORE),
            "prompt_without_feedback": rewrite.author_prompt(*WHERE, product=True, python="/python"),
            "prompt_beside": rewrite.author_prompt(*WHERE, beside=True, **MORE),
            "prompt_with_space": rewrite.author_prompt(*WHERE, space=SPACE, **MORE),
            "instructions": "\n".join(rewrite.product_instructions()),
        }
        self.assertEqual({name: sha(text) for name, text in found.items()}, EXACT)
        # ... whether the caller says nothing of the mode or says that it is not visual.
        self.assertEqual(rewrite.author_prompt(*WHERE, visual=False, **MORE), found["prompt"])
        self.assertEqual("\n".join(rewrite.product_instructions("exact")), found["instructions"])

    def test_every_entry_an_exact_job_reads_is_what_it_was(self):
        entries = prompts.entries()
        self.assertEqual({key: sha(whole(key)) for key in ENTRIES}, ENTRIES)
        # The parts of a template and the entries of a visual job are beside them, each under a name of its own, and
        # there is no other.
        self.assertEqual({key for key in entries if key.startswith("author.product.")},
                         set(ENTRIES) | set(EXACT_PARTS) | set(VISUAL_ENTRIES))
        for key, slots in PARTS.items():
            self.assertLessEqual(set(slots), set(entries[key]["slots"]), key)

    def test_a_template_holds_what_both_jobs_read_and_a_part_only_what_its_own_job_reads(self):
        # A sentence stands in one entry: what an exact and a visual job both read is in the template, and the part of
        # one job holds no sentence of the other's part (tests/test_prompt_catalog.py holds every entry to that; this
        # says where the sentences of these entries are).
        entries = prompts.entries()
        for key, slots in PARTS.items():
            for slot in slots:
                exact, visual = entries[key + "." + slot]["text"], entries[key + "." + slot + ".visual"]["text"]
                self.assertNotEqual(exact, visual, key + "." + slot)
                for name, text in ((key + "." + slot, exact), (key + "." + slot + ".visual", visual)):
                    self.assertTrue(text.strip() and "${" + slot + "}" not in text, name)
                    self.assertEqual(entries[name]["roles"], entries[key]["roles"], name)
                self.assertEqual(entries[key]["text"].count("${" + slot + "}"), 1, key)
        # What the job's Python fills is a slot of the part that names it, and of no other.
        self.assertEqual({key for key in (*EXACT_PARTS, *(name + ".visual" for name in EXACT_PARTS)) if entries[key].get("slots")},
                         {"author.product.running.compare.visual"})

    def test_no_text_of_a_visual_job_is_in_an_exact_job_s_prompt(self):
        exact = rewrite.author_prompt(*WHERE, space=SPACE, **MORE)
        for words in ("product-measure", "within the bounds", "feedback.product.bounds", "feedback.product.used",
                      "goes on looking the same", "what an exact comparison forbids"):
            self.assertNotIn(words, exact)


class VisualPromptTests(unittest.TestCase):
    def setUp(self):
        self.text = rewrite.author_prompt(*WHERE, visual=True, **MORE)

    def test_the_prompt_of_a_visual_job_is_made_of_that_job_s_texts_and_of_every_product_job_s_rules(self):
        text = self.text
        self.assertTrue(text.startswith("Make one unit of this project smaller while the film the project renders goes on "
                                        "looking the same."))
        self.assertIn(rewrite.product_task(visual=True), text)
        self.assertIn(prompts.text("author.product.fidelity.visual"), text)
        self.assertIn(rewrite.product_running("/python", visual=True), text)
        self.assertIn("/python -P -m nanolize product-measure KEPT NEW --json", rewrite.product_running("/python", visual=True))
        # Each of that job's parts stands in it whole, and no part of an exact job.
        for name in EXACT_PARTS:
            if name.startswith("author.product.feedback."):  # (a note of the feedback is no part of the prompt)
                continue
            own = prompts.entries()[name + ".visual"]
            said = prompts.render(name + ".visual", command=rewrite.measure_command("/python")) if own.get("slots") \
                else own["text"]
            self.assertIn(said, text, name)
            self.assertNotIn(prompts.text(name), text, name)
        # What a hand-in is refused for, how to count and what is left alone are every product job's, word for word.
        for name in ("author.product.rules", "author.product.conduct"):
            self.assertIn(prompts.text(name), text)
        self.assertIn("/python -P -m nanolize count-tokens .", text)
        self.assertIn("Behavior feedback: /workspace/.nanolize-rewrite/feedback.json", text)
        self.assertTrue(text.endswith("\n"))
        # Its paragraphs stand in the order of an exact job's prompt.
        order = [text.index(words) for words in ("The project's purpose is its product", "The comparison is of pictures",
                                                 "You may build and run the project here", "The job refuses a whole hand-in",
                                                 "To see a size", "Do not commit, push or merge", "Authoring workspace: ")]
        self.assertEqual(order, sorted(order))

    def test_an_author_whose_job_runs_beside_others_is_told_so_as_an_exact_job_s_is(self):
        said = prompts.text("shared.other_processes")
        self.assertNotIn(said, self.text)
        beside = rewrite.author_prompt(*WHERE, visual=True, beside=True, **MORE)
        self.assertEqual(beside, self.text + said + "\n")
        exact, alone = rewrite.author_prompt(*WHERE, beside=True, **MORE), rewrite.author_prompt(*WHERE, **MORE)
        self.assertEqual(exact[len(alone):], beside[len(self.text):])  # the same words in the same place

    def test_nothing_of_an_exact_comparison_is_asked_of_a_visual_job_s_author(self):
        for body in (prompts.text("author.product.fidelity"), rewrite.product_running("/python"), rewrite.product_task()):
            self.assertNotIn(body, self.text)
        for words in ("The comparison is exact", "A rewrite that is equal in mathematics is not equal here",
                      "frame by frame and sample by sample", "compare the outputs byte for byte",
                      "while every render stays what it is", "Changing how a value is computed is not"):
            self.assertNotIn(words, self.text)

    def test_what_an_exact_comparison_forbids_is_open_and_four_things_stay(self):
        fidelity = prompts.text("author.product.fidelity.visual")
        for words in ("the order and the grouping in which a floating-point expression is evaluated and the types of its "
                      "intermediate values", "the mathematical functions it calls", "the widths of integers",
                      "the order of accumulations and of traversals", "how the work is divided among threads and processes",
                      "make one computation of several that are nearly the same",
                      "leave out a step whose contribution does not show", "lower the precision of a table or of a constant",
                      "remove what only another size, length or option of the render needs"):
            self.assertIn(words, fidelity)
        for words in ("Four things stay as they are in every candidate.", "The seeds of random numbers:",
                      "The compiler, its options and definitions, the language standard and the libraries linked:",
                      "The encoder's command and its settings:",
                      "the names of the pictures, their number, their order, their size and their format",
                      # ... which a render has to leave also where its film is the original's (product_runs._unleft)
                      "which the render leaves where the original's leaves them",
                      "is different also where its film is the original's"):
            self.assertIn(words, fidelity)
        # The five figures are named as the job's records name them, and the bounds are no author's to change.
        for name in FIGURES:
            self.assertIn(name + ",", fidelity)
        # Four of them are read in the channel where each is greatest; far_pixels is of a pixel, counted once
        # wherever one of its channels is that far (the measure and its test: product_visual).
        self.assertIn("each but far_pixels in the channel where it is greatest: largest_block,", fidelity)
        self.assertIn("far_pixels, the percentage of the pixels that differ by %d levels or more in any of their channels, "
                      "each pixel counted once; flicker," % product_visual.FAR, fidelity)
        self.assertNotIn("each in the channel where it is greatest", fidelity)
        self.assertIn("neither you nor the job changes one or chooses among them", fidelity)
        self.assertIn("a reading equal to its bound is within", fidelity)

    def test_the_author_is_told_that_only_the_declared_commands_film_is_held_and_how_the_bounds_are_shared(self):
        task = rewrite.product_task(visual=True)
        for words in ("Only what the declared commands render is held to anything, at the size and the length they render "
                      "it: no other size, length or option of the project is rendered or compared.",
                      "what only another size, length or option of the render needs",
                      "the film has to be what the original's encoder step writes of the candidate's own pictures",
                      "A candidate that is outside a bound is never delivered",
                      "The bounds are the whole candidate's and not your unit's",
                      "never against the candidate before it",
                      "the job keeps the changes that save the most code for what they use of a bound, gives each of the "
                      "others back to its author once and puts back the ones that still do not fit",
                      # where that choice is made, and where the change that came first keeps the bound
                      # (tests/test_product_fit.py holds the order to each of the three)
                      "Among the units that are written at the same time (those of one layer, 20 at most), where the "
                      "changes are within the bounds each and outside them together, the job keeps",
                      "Between units that are written one after another there is no such choice: what an earlier change "
                      "uses of a bound stays its own, and a later change that does not fit on top of it goes back to its "
                      "author, twice at most, and is put back where that does not help, however much it saves.",
                      "Where the product declares a quick command (tier probe), all of this is decided by the quick "
                      "command's pictures alone; the delivered commands are compared once at the end, and where a film is "
                      "outside a bound there, the changes are put on again one at a time in the order they were written "
                      "and each one that does not fit is put back whole, with no call to its author."):
            self.assertIn(words, task)
        # The numbers the text names are the order's own.
        self.assertEqual((order.GROUP, order.MAX_REPAIRS), (20, 2))

    def test_the_author_measures_two_of_its_own_renders_by_the_job_s_figures(self):
        running = rewrite.product_running("/python", visual=True)
        self.assertEqual(rewrite.measure_command("/py thon"), "'/py thon' -P -m nanolize product-measure KEPT NEW --json")
        for words in ("measure the new pictures against the ones you kept: /python -P -m nanolize product-measure KEPT NEW "
                      "--json (each side",
                      "each side is a directory of pictures",
                      "share (the largest share of a bound that a figure uses: 1 is the bound)",
                      # (tests/test_product_visual.py holds the command to these endings)
                      "It ends with status 1 where a picture is outside a bound or the two sides are not the same number "
                      "of pictures, with the figures printed all the same: that is its answer, and only status 2 is a "
                      "failure of the command.",
                      "What you measure is your change against the candidate you started from; the job measures the whole "
                      "candidate against the original", "The job's own comparison decides.",
                      "every file you leave in this workspace is handed in"):
            self.assertIn(words, running)
        # The command holds every figure of the version; the job holds a quick command to four of them (flicker is
        # measured there and decides nothing), so the two can differ on the quick command's pictures, and only so.
        from nanolize.job_tools import product as freeze
        self.assertEqual(freeze.UNHELD_AT, {"probe": {"flicker": "probe"}})
        self.assertFalse([name for name, limit in product_visual.limits(product_visual.VERSION).items() if "unheld" in limit])
        self.assertIn("It holds every figure, and the job does not hold flicker at a quick command (tier probe), whose "
                      "pictures may be a sample of the film's frames: on such pictures it may say that flicker is outside "
                      "where the job's comparison holds.", running)
        # The names the text gives are the keys of the document that command prints (what it prints without --json is
        # a sentence and a line a figure, with none of them): of the verdict within and share, and of each of the
        # five figures its reading, its bound, its share, frames and outside.
        said = prompts.entries()["author.product.running.compare.visual"]["text"]
        answer = product_visual.judge([[1.0, 0.5, 0.25, 0.0, 0.5]], product_visual.limits())
        self.assertIn("It prints the five figures as the job reads them: within (", said)
        self.assertEqual(len(answer["figures"]), 5)
        for name in ("within", "share"):
            self.assertIn(name + " (", said)
            self.assertIn(name, answer)
        for name in ("frames", "outside"):
            self.assertIn("(" + name + ")", said)
        for figure in answer["figures"].values():
            self.assertGreaterEqual(set(figure), {"reading", "bound", "share", "frames", "outside"})

    def test_a_space_is_no_part_of_a_visual_job_s_prompt_and_another_job_reads_no_word_of_one(self):
        # A job whose product declares a space never compares visually: the word is not passed on.
        self.assertEqual(rewrite.author_prompt(*WHERE, visual=True, space=SPACE, **MORE), self.text)
        ordinary = rewrite.author_prompt("/workspace", "/workspace/contract.json", python="/python", controller=True)
        self.assertEqual(rewrite.author_prompt("/workspace", "/workspace/contract.json", python="/python", controller=True,
                                               visual=True), ordinary)
        self.assertNotIn("product-measure", ordinary)

    def test_the_workspace_s_contract_and_its_caller_s_word_say_which_prompt_an_author_reads(self):
        base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for mode in ("product", "rewrite"):
            root = base / mode
            (root / ".nanolize-rewrite").mkdir(parents=True)
            (root / ".nanolize-rewrite" / "contract.json").write_text(json.dumps({"schema_version": 1, "mode": mode}))
        paths = rewrite.runner_paths(base / "product")
        self.assertTrue(rewrite.runner_prompt(paths, visual=True).startswith(
            "Make one unit of this project smaller while the film"))
        self.assertTrue(rewrite.runner_prompt(paths).startswith(
            "Make one unit of this project smaller without changing what the project renders."))
        other = rewrite.runner_paths(base / "rewrite")
        self.assertEqual(rewrite.runner_prompt(other, visual=True, controller=True), rewrite.runner_prompt(other, controller=True))


class ModeTests(unittest.TestCase):
    """The caller's word: read from the contract the job sealed, never from the workspace."""

    def job(self, contract=None, raw=None):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        if contract is not None or raw is not None:
            (root / "product").mkdir()
            (root / "product" / "contract.json").write_text(raw if raw is not None else json.dumps(contract))
        return {"job_dir": str(root)}

    def test_a_job_compares_visually_where_its_sealed_contract_says_so_and_nowhere_else(self):
        seal = product_contract.seal_acceptance
        self.assertTrue(execution.compares_visually(self.job(sealed())))
        for contract in (None,  # no product job, or one that has not frozen
                         {"match": "exact"},  # sealed before there was a record
                         {"match": "exact", "acceptance": seal("exact")},
                         {"match": "exact", "acceptance": seal("visual", "exact", why="no_pictures")},  # asked, and not used
                         {"match": "tolerance", "acceptance": seal("visual", "exact", why="hidden_values")},
                         # A record that does not read: its authors write as for an exact comparison.
                         {"match": "exact", "acceptance": seal("visual", "visual", bounds=1, at="pictures")},
                         {"match": "visual", "acceptance": {"mode": "visual"}}, {"match": "visual"}):
            with self.subTest(contract=contract):
                self.assertFalse(execution.compares_visually(self.job(contract)))
        self.assertFalse(execution.compares_visually(self.job(raw="not json")))
        self.assertFalse(execution.compares_visually(self.job(raw="[]")))
        self.assertFalse(execution.compares_visually({}))

    def test_the_author_s_session_is_started_with_the_prompt_of_the_job_s_mode(self):
        seen = {}

        def prompt(paths, **said):
            seen.update(said)
            raise RuntimeError("far enough")
        for contract, visual in ((sealed(), True), ({"match": "exact", "acceptance": product_contract.seal_acceptance("exact")}, False)):
            config = {**self.job(contract), "runner_argv": ["true"], "strategy": {"name": "product"}}
            (Path(config["job_dir"]) / "authoring").mkdir()
            with patch.object(execution, "_authoring_repository"), patch.object(rewrite, "runner_prompt", prompt), \
                    patch.object(execution, "_progress", return_value={}), self.assertRaisesRegex(RuntimeError, "far enough"):
                execution._run_runner(config, 0)
            self.assertIs(seen["visual"], visual)


class ContractTests(unittest.TestCase):
    def test_a_contract_never_states_the_rules_of_a_comparison_its_job_may_not_make(self):
        exact, other = rewrite.product_instructions("exact"), rewrite.product_instructions("visual")
        self.assertEqual(exact, [prompts.text("author.product." + name) for name in ("fidelity", "rules", "conduct")])
        self.assertEqual(other, [prompts.text("author.product." + name) for name in ("fidelity.settled", "rules", "conduct")])
        settled = prompts.text("author.product.fidelity.settled")
        for words in ("that is settled when the job freezes, after this file is written: feedback.product.match says it",
                      "exact, or tolerance: every decoded frame and every audio sample has to be the original's",
                      "visual: the pictures that the render gives its encoder have to lie within fixed bounds of the original's",
                      "The prompt of each call states what stays as it is and what may change under the job's own: go by it."):
            self.assertIn(words, settled)
        # Neither comparison's rules are in it: what an author may change is the prompt's to say.
        for words in ("hypot", "the order in which each floating-point expression is evaluated", "Four things stay"):
            self.assertNotIn(words, settled)

    def test_the_block_s_accept_decides_what_the_contract_of_the_workspace_states(self):
        from nanolize.capabilities import plan_capabilities

        def stated(**more):
            base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
            product_sample.project(base / "film", commit=False)
            for name in product_sample.UNUSED:
                (base / "film" / name).unlink()
            for arguments in (("init", "--quiet", "--initial-branch=main"), ("add", "--all"),
                              ("-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid", "commit", "--quiet",
                               "--message", "The film")):
                subprocess.run(["git", *arguments], cwd=base / "film", check=True, capture_output=True)
            manifest = {"schema_version": 1, "name": "Film", "goal": "Render the film", "checks": [],
                        "product": {**json.loads(product_sample.PRODUCT.read_text()), **more},
                        "capabilities": [
                            {"id": "product", "label": "The film", "required": True},
                            {"id": "unit-shared", "label": "Shared", "parent": "product", "paths": ["src/common.h"]},
                            {"id": "unit-scene-a", "label": "Scene A", "parent": "product", "paths": ["src/scene_a.c"],
                             "depends_on": ["unit-shared"]},
                            {"id": "unit-scene-b", "label": "Scene B", "parent": "product", "paths": ["src/scene_b.c"],
                             "depends_on": ["unit-shared"]},
                            {"id": "unit-driver", "label": "Driver", "parent": "product",
                             "paths": ["render.sh", "tools/score.py"]}]}
            return rewrite.contract(plan_capabilities(base / "film", manifest))["instructions"]
        self.assertEqual(stated(accept="exact"), rewrite.product_instructions("exact"))
        self.assertEqual(stated(), rewrite.product_instructions("visual"))  # a block that names none asks for the pictures
        self.assertEqual(stated(accept="visual"), rewrite.product_instructions("visual"))


class FeedbackTests(jobs.ProductJob, unittest.TestCase):
    def seal(self, contract):
        directory = self.job_dir / "product"
        directory.mkdir(exist_ok=True)
        (directory / "contract.json").write_text(json.dumps(contract))

    def test_a_call_of_a_visual_job_is_told_the_bounds_and_what_is_used_of_them(self):
        self.start(max_attempts=3)
        self.call("start_from_original")
        self.seal(sealed(film={"out/film.mp4": limits()}))
        observed = {"kind": "product", "tier": "full", "candidate": "candidate-1", "match": "visual", "outcome": "within_bounds",
                    "commands": [
                        {"id": "film", "tier": "full", "status": "within_bounds", "difference": {"visual": {
                            "out/film.mp4": {"within": True, "share": 0.4, "worst": "mean_block", "pictures": 48, "figures": {}},
                            "out/title.mp4": {"within": True, "share": 0.7, "worst": "flicker", "pictures": 12, "figures": {}}}}},
                        {"id": "other", "tier": "full", "status": "identical"},
                        # (A command that is outside uses no part of a bound: it is a repair's, which is told its readings.)
                        {"id": "outside", "tier": "full", "status": "different", "difference": {"visual": {
                            "out/o.mp4": {"within": False, "share": 1.4, "worst": "flicker", "pictures": 12, "figures": {}}}}},
                        {"id": "hidden-1", "tier": "hidden", "status": "within_bounds", "difference": {"visual": {
                            "out/h.mp4": {"within": True, "share": 0.9, "worst": "mean_pixel"}}}}]}
        with patch.object(ledger, "current", return_value=(None, observed)):
            self.call("run_agent", instructions="trim", capabilities=["core"])
        product = self.seen(1)["product"]
        self.assertEqual(product["note"], product_steps.note(visual=True))
        self.assertEqual(product["match"], "visual")
        self.assertEqual(product["bounds"], {"version": 1, "figures": {
            "largest_block": 2.0, "mean_block": 0.5, "mean_pixel": 1.0, "far_pixels": 0.5, "flicker": 2.0}})
        # Of each declared command that is within the bounds without being the original's film: its largest share.
        self.assertEqual(product["used"], [{"id": "film", "tier": "full", "share": 0.7, "worst": "flicker"}])
        self.assertEqual(product["unit"], {"ids": ["core"], "files": ["core.py"]})
        written = json.dumps(self.seen(1))
        for words in ("f" * 64, "9" * 64, "hidden", '"pictures"'):  # no digest, no hidden value, nothing of the reference
            self.assertNotIn(words, written)
        note = product["note"]
        for words in ("match says how the job compares: visual, by the pictures the encoder reads.",
                      "bounds says what those pictures are held to: version (the version of the fixed bounds) and figures",
                      "the narrowest among the outputs", "What is used is not there for your change."):
            self.assertIn(words, note)

    def test_the_note_of_a_visual_job_is_every_product_job_s_with_the_sentence_on_the_comparison_replaced(self):
        # One sentence of the note says how the job compares. A visual job reads its own sentences in that place and
        # every other word as every product job reads it: what a call is told of its unit (the functions and the
        # lines that never ran, above all) is the same in both, because it is one entry.
        every, visual = product_steps.note(), product_steps.note(visual=True)
        exact = " " + prompts.text("author.product.feedback.match")
        self.assertEqual(exact, " match says how the job compares: exact, or tolerance where the original's own renders differ.")
        self.assertEqual(every.count(exact), 1)
        before, after = every.split(exact)
        self.assertTrue(before.startswith("unit names what this call may change") and "unit.unrun_lines lists" in before)
        self.assertEqual(after, " A field the job has nothing for is absent.")
        self.assertEqual(visual, before + " " + prompts.text("author.product.feedback.match.visual") + after)
        own = prompts.text("author.product.feedback.match.visual")
        self.assertTrue(own.startswith("match says how the job compares: visual, by the pictures the encoder reads. bounds says"))
        self.assertTrue(own.endswith(" What is used is not there for your change."))
        for words in ("exact", "tolerance", "${"):
            self.assertNotIn(words, own)
        self.assertNotIn("${", visual)

    def test_a_bound_is_the_narrowest_among_the_outputs_and_nothing_is_used_where_every_film_is_the_original_s(self):
        self.start(max_attempts=3)
        self.call("start_from_original")
        self.seal(sealed(film={"out/film.mp4": limits({"mean_pixel": 1.8, "flicker": 3.0}), "out/b.mp4": limits({"flicker": 2.5})},
                         small={"out/s.mp4": limits({"mean_pixel": 1.2, "flicker": 4.0})}))
        self.call("run_agent", instructions="trim", capabilities=["core"])
        product = self.seen(1)["product"]
        self.assertEqual(product["bounds"]["figures"], {"largest_block": 2.0, "mean_block": 0.5, "mean_pixel": 1.0,
                                                        "far_pixels": 0.5, "flicker": 2.5})
        self.assertNotIn("used", product)

    def test_what_a_sealed_contract_says_of_the_bounds(self):
        bounds = product_steps.visual_bounds
        self.assertEqual(bounds(sealed(film={"out/film.mp4": limits()}))["version"], 1)
        self.assertEqual(list(bounds(sealed(film={"out/film.mp4": limits()}))["figures"]), FIGURES)  # in the order a result names them
        seal = product_contract.seal_acceptance
        for contract in ({}, {"match": "exact"}, {"match": "exact", "acceptance": seal("visual", "exact", why="no_pictures")},
                         {"match": "tolerance", "acceptance": seal("exact")},
                         {"match": "exact", "acceptance": seal("visual", "visual", bounds=1, at="pictures")},  # two things said
                         {"match": "visual", "acceptance": {"asked": "visual"}}):
            with self.subTest(contract=contract):
                self.assertIsNone(bounds(contract))
        # A contract whose commands do not read gives the version and no figure; no value that is no bound is one.
        self.assertEqual(bounds({**sealed(), "commands": []}), {"version": 1, "figures": {}})
        odd = sealed(film={"out/film.mp4": {"mean_pixel": {"bound": True}, "flicker": {"bound": -1}, "mean_block": 3,
                                            "largest_block": {"bound": 2.5}, "other": {"bound": 9.0}}})
        self.assertEqual(bounds(odd), {"version": 1, "figures": {"largest_block": 2.5}})

    def test_an_exact_job_s_feedback_is_what_it_was(self):
        self.start(max_attempts=3)
        self.call("start_from_original")
        self.seal({"match": "exact", "acceptance": product_contract.seal_acceptance("visual", "exact", why="no_pictures"),
                   "commands": {"film": {"digest": "f" * 64}}})
        self.call("run_agent", instructions="trim", capabilities=["core"])
        self.assertEqual(self.seen(1)["product"], {"note": product_steps.note(),
                                                   "unit": {"ids": ["core"], "files": ["core.py"]}, "match": "exact"})

    def test_a_repair_of_a_visual_job_is_told_what_every_figure_reads(self):
        self.start(max_attempts=3)
        self.call("start_from_original")
        self.seal(sealed(film={"out/film.mp4": limits()}))
        figures = {name: {"reading": 0.1, "bound": bound["bound"], "share": 0.1 / bound["bound"], "frames": [3], "outside": []}
                   for name, bound in limits().items()}
        figures["largest_block"] = {"reading": 2.6, "bound": 2.0, "share": 1.3, "frames": [7, 8, 3], "own": 0.2,
                                    "outside": [[index, index] for index in range(0, 60, 2)]}
        observed = {"kind": "product", "tier": "full", "candidate": "candidate-1", "match": "visual", "outcome": "different",
                    "commands": [{"id": "film", "tier": "full", "status": "different", "bytes_equal": False, "difference": {
                        "equal": False, "outputs": ["out/film.mp4"], "segments": [], "structure": [],
                        "streams": [{"output": "out/film.mp4", "stream": 0, "type": "video", "units": [48, 48], "equal": 40,
                                     "differs": [[7, 14]], "first": 7, "timing": []}],
                        "visual": {
                            "out/film.mp4": {"within": False, "bounds": 1, "share": 1.3, "worst": "largest_block", "pictures": 48,
                                             "figures": figures, "missing": ["frames/0047.png", 5], "missed": 9,
                                             "film": {"held": False, "why": "input_changed", "paths": ["title.txt"],
                                                      "sha256": "8" * 64},
                                             "evidence": ["/job/product/evidence/7.png"], "nearest": {"sha256": "7" * 64}},
                            "out/b.mp4": {"error": "the decoder did not run"},
                            # (Pictures that are another number and format than the original's: nothing is read of them.)
                            "out/c.mp4": {"within": False, "film": None, "missing": [], "nearest": None, "similarity": None,
                                          "evidence": [], "unreadable": "Unreadable: /job/product/packs/c.nut",
                                          "facts": {"pictures": [48, 47], "pix_fmt": ["rgb24", "rgba"], "secret": [1, 2],
                                                    "picture": ["1920x1080", {"w": 1}], "readable": [True]}},
                            "out/a.mp4": {"within": True, "share": 0.2, "worst": "flicker", "pictures": 12, "figures": {},
                                          "film": {"held": True, "why": None}}}}}]}
        with patch.object(ledger, "current", return_value=(None, observed)):
            self.call("run_agent", role="repair", instructions="trim", capabilities=["core"])
        found = self.seen(1)["product_difference"]
        self.assertEqual(found["note"], product_steps.difference_note(visual=True))
        # (The note itself, and not only that the call is given it: the one template with a visual job's two parts.)
        key = "author.product.feedback.difference"
        self.assertEqual(found["note"], prompts.render(key, compared=prompts.text(key + ".compared.visual"),
                                                       correct=prompts.text(key + ".correct.visual")))
        self.assertEqual((found["match"], found["candidate"]), ("visual", "candidate-1"))
        [command] = found["commands"]
        # Every output the comparison says something of, in the order of the paths: not the one it could not look at.
        self.assertEqual([entry["output"] for entry in command["outputs"]], ["out/a.mp4", "out/c.mp4", "out/film.mp4"])
        # Where the pictures are not the original's in number or format: the two values of each, by name and type.
        self.assertEqual(command["outputs"][1], {"output": "out/c.mp4", "figures": {},
                                                 "facts": {"pictures": [48, 47], "pix_fmt": ["rgb24", "rgba"]}})
        film = command["outputs"][2]
        self.assertEqual({key: film[key] for key in ("share", "worst", "pictures")},
                         {"share": 1.3, "worst": "largest_block", "pictures": 48})
        self.assertEqual(film["figures"]["largest_block"], {
            "reading": 2.6, "bound": 2.0, "share": 1.3, "frames": [7, 8, 3],
            "outside": [[index, index] for index in range(0, 2 * product_steps.MAX_RANGES, 2)]})
        self.assertEqual(set(film["figures"]), set(FIGURES))
        self.assertEqual((film["missing"], film["missed"]), (["frames/0047.png"], 9))  # paths of the candidate's own tree
        self.assertEqual(film["film"], {"held": False, "why": "input_changed", "paths": ["title.txt"]})
        self.assertEqual(command["outputs"][0]["film"], {"held": True})
        self.assertEqual(command["streams"][0]["first"], 7)  # how the film itself differs is told as it always was
        # Readings, bounds, counts and the candidate's own paths: no digest, no picture, no place of the job.
        written = json.dumps(self.seen(1))
        for words in ("8" * 64, "7" * 64, "9" * 64, "evidence", "nearest", "/job/", "the decoder did not run", '"own"',
                      "secret", "similarity", "Unreadable", '"readable"'):
            self.assertNotIn(words, written)
        note = found["note"]
        for words in ("share (the largest share of a bound that a figure uses: above 1 is outside the bound)",
                      "outside (the ranges of pictures that read above the bound)",
                      "re_encode_differs", "encoder_failed", "input_changed",
                      # (an output whose pictures were not measured, missing or facts, has no film: the encoder's
                      # step is not run on them)
                      "and film, where it is there, says whether the film the candidate wrote is",
                      "by their paths in your own tree (the first five of them; missed says how many there are)",
                      # (a film that is the original's and whose command's render did not leave the pictures)
                      "A film that is the original's is listed too where its command's render did not leave those pictures "
                      "(missing) or left them in another size or format (facts, here of the first picture alone, the one "
                      "that is opened of such a film; readable where it is no picture): no stream of that film differs",
                      "a figure whose share is above 1 has to come down by what is above its bound, and your unit's change "
                      "is all you can take that from",
                      "Nothing here is a picture of the original's render or a pixel of one"):
            self.assertIn(words, note)

    def test_what_a_repair_is_told_of_the_pictures_is_cut_to_a_length(self):
        outputs, named = product_steps.MAX_OUTPUTS, product_steps.MAX_NAMED
        verdicts = {"out/%02d.mp4" % index: {"within": False, "share": 1.5, "worst": "flicker", "pictures": 3, "figures": {},
                                             "missing": ["frames/%03d.png" % at for at in range(named + 5)], "missed": named + 5,
                                             "film": {"held": False, "why": "input_changed",
                                                      "paths": ["in/%03d.txt" % at for at in range(named + 5)]}}
                    for index in range(outputs + 2)}
        told = product_steps._pictures(verdicts)
        self.assertEqual([entry["output"] for entry in told], ["out/%02d.mp4" % index for index in range(outputs)])
        self.assertEqual((told[0]["missing"], told[0]["missed"]), (["frames/%03d.png" % at for at in range(named)], named + 5))
        # (How many are missing is a number, or it is not told.)
        for no_number in ("7", True, None, [7]):
            self.assertEqual(product_steps._pictures({"out/a.mp4": {"missing": ["frames/000.png"], "missed": no_number}}),
                             [{"output": "out/a.mp4", "figures": {}, "missing": ["frames/000.png"]}])
        self.assertEqual(told[0]["film"]["paths"], ["in/%03d.txt" % at for at in range(named)])
        self.assertEqual((outputs, named), (8, 20))
        for nothing in (None, {}, [], "visual", {"out/a.mp4": {"error": "unreadable"}}, {"out/a.mp4": None}):
            self.assertEqual(product_steps._pictures(nothing), [])

    def test_a_repair_of_an_exact_job_is_told_what_it_always_was(self):
        self.start(max_attempts=3)
        self.call("start_from_original")
        observed = {"kind": "product", "tier": "full", "candidate": "candidate-1", "match": "exact", "outcome": "different",
                    "commands": [{"id": "film", "tier": "full", "status": "different", "difference": {
                        "streams": [{"output": "out/film.mp4", "stream": 0, "type": "video", "units": [48, 48], "equal": 40,
                                     "differs": [[7, 14]], "first": 7, "timing": []}],
                        # (No exact comparison writes this: were it there, an exact job's repair would still not read it.)
                        "visual": {}}}]}
        with patch.object(ledger, "current", return_value=(None, observed)):
            self.call("run_agent", role="repair", instructions="trim", capabilities=["core"])
        found = self.seen(1)["product_difference"]
        self.assertEqual(found["note"], product_steps.difference_note())
        # (The note itself: the template with an exact job's two parts, which ExactTests holds to what main's entry was.)
        self.assertEqual(found["note"], whole("author.product.feedback.difference"))
        self.assertEqual(found["commands"], [{"id": "film", "tier": "full", "status": "different", "streams": [
            {"output": "out/film.mp4", "stream": 0, "type": "video", "units": [48, 48], "first": 7, "count": 8,
             "differs": [[7, 14]]}]}])


class DocumentTests(unittest.TestCase):
    """docs/product-mode.md says of the authors of a visual job what the code does."""

    def test_the_document_says_what_an_author_of_a_visual_job_is_told(self):
        text = " ".join((Path(__file__).resolve().parents[1] / "docs" / "product-mode.md").read_text(encoding="utf-8").split())
        for words in (
                # which texts, and what they open and keep
                "Which texts an author reads follows the mode the job sealed, not the one that was asked",
                "in a job that holds the film frame for frame every text is what it was",
                "Four things stay as they are in every candidate: the seeds, the compiler with its options and libraries, "
                "the encoder's command, and the names, number, order, size and format of the pictures the encoder is given",
                # numbers, never the reference
                "An author is given numbers and never a picture of the original's render or a pixel of one",
                "`feedback.product.bounds`", "`feedback.product.used`", "`nanolize product-measure <kept> <new> --json`"):
            self.assertIn(words, text)
        # The command an author is given is the one the document names.
        self.assertTrue(rewrite.measure_command("/python").endswith(" -m nanolize product-measure KEPT NEW --json"))


if __name__ == "__main__":
    unittest.main()
