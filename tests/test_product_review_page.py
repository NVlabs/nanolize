# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The page a review of a product manifest serves: what the address in its receipt opens.

A product manifest has no selection: its job is submitted by the host agent with the code of the
receipt. The address in that receipt opened the selection page of any plan, with presets, a tree
whose units could be unticked and a Submit that the service refused. The page's script now draws
the product contract, read-only, for a plan that carries the block (tests/review-product.test.cjs
holds the page). This module holds the two ends together with a review as a host starts it: the
page its service answers at the receipt's address carries the block as ids, tiers, outputs and
counts, holds nothing of a command's arguments or environment, and its script, run over the
page's own data, shows the commands and nothing to choose. Nothing here renders, and no job is
started.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

import product_sample
from nanolize.execution_server import start_execution_review, stop_execution_review

HARNESS = Path(__file__).resolve().parent / "viewer_page_harness.cjs"
SECRET = "private-argument-and-value-unique-marker"
PRIVATE = "/private/owner/keys"
# What the page shows of itself, asked of the page's own script over a stand-in for the document.
SHOWN = """
const {openPage} = require(process.argv[1]);
const page = openPage(JSON.parse(require("node:fs").readFileSync(0, "utf8")), {location: {hostname: "127.0.0.1", protocol: "http:"}});
const doc = page.context.document, texts = selector => doc.querySelectorAll(selector).map(node => node.textContent);
process.stdout.write(JSON.stringify({
  commands: doc.querySelectorAll("#product-contract .product-commands li").map(row => row.children.map(child => child.textContent)),
  facts: doc.querySelectorAll("#product-contract .product-facts div").map(row => row.children.slice(0, 2).map(child => child.textContent)),
  says: texts(".workflow-choice p"), controls: texts("button, input, select, textarea"),
  choosing: ["#scope-core", "#scope-all", "#submit-button", "#export-button", "#capability-tree", ".node-check", "#chat-input"].filter(selector => doc.querySelector(selector)),
  requests: page.requests}));
"""


def manifest():
    """The sample film's manifest, with values in its block that no page may show."""
    block = json.loads(product_sample.PRODUCT.read_text())
    block["env"] = {"FILM_KEY": SECRET}
    block["build"] = [{"argv": ["sh", "-c", "true", SECRET, PRIVATE], "env": {"FILM_KEY": SECRET}, "network": True}, {"argv": ["true"]}]
    for command in block["commands"]:
        command["argv"] = [*command["argv"], SECRET, PRIVATE]
        command["env"] = {"FILM_KEY": SECRET}
    return {"schema_version": 1, "name": "Sample film", "goal": "Render the film", "checks": [],
            "capabilities": [
                {"id": "product", "label": "The film", "required": True},
                {"id": "unit-scenes", "label": "Scenes", "parent": "product",
                 "paths": ["src/common.h", "src/scene_a.c", "src/scene_b.c"]},
                {"id": "unit-driver", "label": "Driver", "parent": "product", "paths": ["render.sh", "tools/score.py"]},
                {"id": "unit-rest", "label": "Rest", "parent": "product",
                 "paths": ["src/unused_backend.c", "tools/preview.py"]}],
            "product": block}


class ReviewPageTests(unittest.TestCase):
    """One review of the sample film, started as a host starts it, and the page at its receipt's address."""

    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        base = Path(temporary.name).resolve()
        product_sample.project(base / "film")
        (base / "manifest.json").write_text(json.dumps(manifest()))
        cls.receipt = start_execution_review(base / "film", base / "manifest.json", base / "state",
                                             runner_argv=[sys.executable, "-c", "pass"], allow_execution=True)
        cls.addClassCleanup(stop_execution_review, base / "state", cls.receipt["review_id"])
        with build_opener(ProxyHandler({})).open(cls.receipt["url"], timeout=30) as answer:  # this machine's service, never a proxy
            cls.document = answer.read().decode("utf-8")

    def test_the_review_is_one_a_host_submits(self):
        # What the page says of itself is what the receipt gives the host: the code to submit with, and the commands.
        self.assertIn("submit_code", self.receipt)
        self.assertEqual([command["id"] for command in self.receipt["product"]["commands"]], ["film-small", "film"])

    def test_the_document_holds_the_block_as_ids_tiers_outputs_and_counts(self):
        for word in (SECRET, PRIVATE, "FILM_KEY"):
            self.assertNotIn(word, self.document, word)
        data = json.loads(re.search(r'<script id="nanolize-data" type="application/json">(.*?)</script>', self.document, re.S).group(1))
        # (The sample's block names no acceptance: it asks for a visual one, and the page is told so in that word.)
        self.assertEqual(data["plan"]["product"], {"kind": "video", "accept": "visual", "build_steps": 2, "build_network": 1, "commands": [
            {"id": "film-small", "tier": "probe", "outputs": ["out/film-32.mp4"], "cpus": 1, "gpus": 0, "timeout": 120},
            {"id": "film", "tier": "full", "outputs": ["out/film-64.mp4"], "cpus": 1, "gpus": 0, "timeout": 120}]})
        self.assertNotIn("product", data["plan"]["manifest"])

    @unittest.skipUnless(shutil.which("node"), "Node.js is needed to run the page's script")
    def test_the_page_of_a_real_review_shows_the_contract_and_nothing_to_choose(self):
        data = re.search(r'<script id="nanolize-data" type="application/json">(.*?)</script>', self.document, re.S).group(1)
        page = json.loads(subprocess.check_output(["node", "-e", SHOWN, str(HARNESS)], input=data, text=True, timeout=120))
        self.assertEqual(page["commands"], [
            ["film-small", "probe", "out/film-32.mp4", "CPUs: 1 · GPUs: 0 · at most 2 min"],
            ["film", "full", "out/film-64.mp4", "CPUs: 1 · GPUs: 0 · at most 2 min"]])
        self.assertEqual(page["facts"], [["Build steps", "2 · 1 with the network"], ["Acceptance", "visual"],
                                         ["Match", "known once the reference is frozen"]])
        self.assertEqual(len(page["says"]), 2)
        self.assertTrue(page["says"][0].startswith("This run needs no selection."), page["says"])
        self.assertIn("the host agent submits the job", page["says"][1])
        # No preset, no checkbox, no Submit, no export, no chat: no control at all, and nothing asked of the service.
        self.assertEqual((page["controls"], page["choosing"], page["requests"]), ([], [], []))


if __name__ == "__main__":
    unittest.main()
