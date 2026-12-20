# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The configuration of a job whose manifest declares a product, and of one whose manifest does not.

A review of a product manifest makes a product job: its configuration holds the normalized block
under ``product`` and the strategy ``product``, has no leaf test policy and compares nothing with
the original's source. What such a review cannot be made with is refused by the option's name, and
only where its caller named it. A job of any other manifest is configured exactly as before: no
key more, and every value the one the code before product mode made (pinned below).
"""
import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from nanolize import execution, strategies

RUNNER = ["python3", "-c", "pass"]  # stands where a job's runner is named; nothing here calls it
BLOCK = {"kind": "video", "commands": [
    {"id": "film-small", "tier": "probe", "argv": ["./render.sh", "64"], "outputs": ["out/film-64.mp4"]},
    {"id": "film", "argv": ["./render.sh"], "outputs": ["out/film.mp4"], "cpus": 8}]}

# Each value of an ordinary job's configuration, as the code before product mode made it for the fixture below
# (the same function run with that version of the package), by its key: twelve characters of the SHA-256 of its
# JSON, the fixture's own directory written as <BASE>. ``operation_contract_digest`` is left out: it follows
# every tool's description, and has tests of its own.
FIXED = {
    "active_lock": "a85d3ff778d8", "base_commit": "76cf008fe043", "candidate_checks": "4f53cda18c2b",
    "check_executor": "4ea38be65a0a", "execution_backend": "0a69f594906d", "installation_checks": "4f53cda18c2b",
    "installation_python": "74234e98afe7", "job_timeout": "69945333b469", "manifest": "dbe2f66f4636",
    "max_attempts": "74234e98afe7", "max_optimization_attempts": "d4735e3a265e", "mode": "f1dcd6eb7834",
    "original": "5ab66007bba7", "prepare_checks": "4f53cda18c2b", "publish_remote": "74234e98afe7",
    "publish_remote_sha256": "74234e98afe7", "report_branch": "7e5a5fdca281", "report_repository": "74234e98afe7",
    "retain_percent": "1a6562590ef1", "root": "13d88ecaf5e0", "runner_argv": "aae08968562a",
    "runner_timeout": "1ba0363418c0", "scope_policy": "152be4ba7bef", "size_measurement": "ff8e79296845",
    "size_target_policy": "d6619c332614"}
CONTROLLER = {**FIXED, "check_validation": "4cf0dc1c269a", "freeze_estimate": "f1c9df0940e9", "strategy": "158a06d2b2cb"}


def product_contract():
    from nanolize import product_contract as module
    return module


class Repository(unittest.TestCase):
    """A small repository with one commit whose id is the same wherever it is made."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()
        self.root = self.base / "original"
        self.root.mkdir()
        (self.root / "core.py").write_text(
            "def read(config, key, default):\n    if key in config:\n        return config[key]\n    return default\n")
        (self.root / "extra.py").write_text("def export(value):\n    return str(value)\n"
                                            + "# Optional feature implementation.\n" * 60)
        (self.root / "tests").mkdir()
        (self.root / "tests" / "test_core.py").write_text("from core import read\nassert read({},'x',9)==9\n")
        environment = {**os.environ, "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z",
                       "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
        for arguments in (("init", "--quiet", "--initial-branch=main"), ("config", "user.name", "Fixture"),
                          ("config", "user.email", "fixture@example.test"), ("add", "."),
                          ("commit", "--quiet", "-m", "Original")):
            subprocess.run(["git", *arguments], cwd=self.root, check=True, capture_output=True, env=environment)
        self.capabilities = [{"id": "app", "label": "App", "parent": None, "required": True},
                             {"id": "core", "label": "Core", "parent": "app", "required": True, "paths": ["core.py"]},
                             {"id": "extra", "label": "Export", "parent": "app", "paths": ["extra.py"],
                              "depends_on": ["core"]}]
        self.ordinary = {"schema_version": 1, "name": "Tiny application", "goal": "Retain falsey values",
                         "capabilities": self.capabilities,
                         "checks": [{"name": "core-contract", "argv": ["python3", "-B", "tests/test_core.py"],
                                     "inputs": ["tests/test_core.py"], "capabilities": ["core"], "compare": "output"}]}
        self.product = {"schema_version": 1, "name": "Tiny film", "goal": "Render the film",
                        "capabilities": self.capabilities, "checks": [], "product": json.loads(json.dumps(BLOCK))}

    def controller(self, manifest, **options):
        return execution.ExecutionController(self.root, manifest, self.base / "state", runner_argv=RUNNER,
                                             allow_execution=True, **options)

    def digests(self, config):
        text = lambda value: json.dumps(value, sort_keys=True, ensure_ascii=True).replace(str(self.base), "<BASE>")
        return {key: hashlib.sha256(text(value).encode()).hexdigest()[:12] for key, value in sorted(config.items())
                if key != "operation_contract_digest"}


class OrdinaryJobTests(Repository):
    """Nothing changes for a job without the new things."""

    def test_a_fixed_job_is_configured_as_before(self):
        made = self.controller(self.ordinary, strategy="fixed")
        self.assertEqual(self.digests(made._config), FIXED)
        self.assertNotIn("product", made._config["manifest"])

    def test_a_controller_job_is_configured_as_before(self):
        made = self.controller(self.ordinary, controller_policy={"runner_argv": RUNNER}, check_validation={})
        self.assertEqual(self.digests(made._config), CONTROLLER)
        self.assertEqual(made._config["strategy"]["name"], "controller")
        self.assertFalse(product_contract().enabled(made._config))
        self.assertEqual(strategies.load(made._config).__name__, "nanolize.strategies.controller")

    def test_the_strategy_of_a_product_job_is_refused_for_it(self):
        with self.assertRaisesRegex(ValueError, "^strategy product is the strategy of a job whose manifest declares a "
                                                "product, and this manifest declares none$"):
            self.controller(self.ordinary, strategy="product")


class ProductJobTests(Repository):
    def test_the_configuration_holds_the_block_and_the_strategy(self):
        contract = product_contract()
        made = self.controller(self.product)  # nothing named: the values every review has
        config = made._config
        self.assertEqual(config["product"], contract.normalize(BLOCK))
        self.assertEqual(config["product"], config["manifest"]["product"])
        self.assertIsNot(config["product"], config["manifest"]["product"])
        self.assertTrue(contract.enabled(config))
        self.assertEqual(config["strategy"], {"name": "product"})
        self.assertIs(strategies.load(config), strategies.product)
        # No test is designed and nothing is knocked out; nothing is compared with the original's source.
        self.assertNotIn("check_validation", config)
        self.assertNotIn("freeze_estimate", config)
        self.assertEqual(config["original_overlap"]["mode"], "off")
        for key in ("prepare_checks", "candidate_checks", "installation_checks"):
            self.assertEqual(config[key], [])
        for key in ("performance", "pair"):
            self.assertNotIn(key, config)
        # Every unit is selected, whatever the preset.
        self.assertEqual(made._plan["selection"]["kept"], ["app", "core", "extra"])
        # The keys of an ordinary controller job, less the leaf test policy, and the three of a product job.
        self.assertEqual(set(config), (set(CONTROLLER) - {"check_validation", "freeze_estimate"})
                         | {"operation_contract_digest", "product", "original_overlap"})

    def test_an_interface_that_passes_its_defaults_on_makes_the_same_job(self):
        plain = self.controller(self.product)
        for options in ({"check_validation": {}},  # the MCP tool's word for "the default policy"
                        {"strategy": "controller", "scope_preset": "core", "retain_percent": 50, "controller_policy": None},
                        {"strategy": "product"}, {"scope_preset": "all"}, {"check_validation": False},
                        {"performance": "off", "original_overlap": "off", "carry": [], "installation_checks": [],
                         "prepare_checks": None, "candidate_checks": [], "known_unstable_checks": []}):
            with self.subTest(options=options):
                made = self.controller(self.product, **options)
                self.assertEqual((made._config, made._profile), (plain._config, plain._profile))
        from nanolize import pair  # an owner's "off" is kept as it is for every job
        self.assertEqual(self.controller(self.product, pair="off")._config, {**plain._config, pair.SETTING: "off"})

    def test_parallel_mode_is_the_one_setting_of_a_controller_policy_it_takes(self):
        made = self.controller(self.product, controller_policy={"parallel": {"enabled": True}})
        self.assertEqual(made._config["strategy"], {"name": "product", "parallel": {
            "enabled": True, "max_agents": 8, "speculation": 2, "widen": True, "layers": False}})
        off = self.controller(self.product, controller_policy={"parallel": {"enabled": False}})
        self.assertEqual(off._config["strategy"], {"name": "product"})
        with self.assertRaisesRegex(ValueError, "controller_policy parallel.speculation must be an integer from 1 to 4"):
            self.controller(self.product, controller_policy={"parallel": {"enabled": True, "speculation": 9}})

    def test_each_option_that_does_not_go_with_it_refuses_the_review(self):
        check = [{"name": "one", "argv": ["true"]}]
        for options, words in (
                ({"strategy": "fixed"}, "strategy fixed"),
                ({"controller_policy": {"runner_argv": RUNNER}}, "controller_policy runner_argv"),
                ({"controller_policy": {"parallel": {"enabled": True}, "max_rounds": 9}}, "controller_policy max_rounds"),
                ({"performance": True}, "performance"),
                ({"pair": "on"}, "pair on"),
                ({"carry": ["extra.py"]}, "carry"),
                ({"check_validation": {"strict": True}}, "check_validation"),
                ({"check_validation": True}, "check_validation"),
                ({"prepare_checks": check}, "prepare_checks"),
                ({"candidate_checks": check}, "candidate_checks"),
                ({"installation_checks": [{"name": "one", "argv": ["{python}", "-c", "pass"]}]}, "installation_checks"),
                ({"known_unstable_checks": ["one"]}, "known_unstable_checks"),
                ({"original_overlap": "on"}, "original_overlap")):
            with self.subTest(options=options), self.assertRaisesRegex(
                    ValueError, "^" + words + " does not go with a product manifest: "):
                self.controller(self.product, **options)
        self.assertFalse((self.base / "state").exists() and list((self.base / "state").iterdir()))  # nothing was made

    def test_a_manifest_read_from_a_file_is_a_product_manifest_too(self):
        path = self.base / "manifest.json"
        path.write_text(json.dumps(self.product))
        self.assertEqual(self.controller(path)._config["strategy"], {"name": "product"})
        with self.assertRaisesRegex(ValueError, "^pair on does not go with a product manifest"):
            self.controller(str(path), pair="on")

    def test_the_review_can_be_made_again_from_what_it_was_made_with(self):
        # What a review service rebuilds its controller from (its options) gives the same job configuration.
        made = self.controller(self.product, controller_policy={"parallel": {"enabled": True}}, check_validation={})
        again = execution.ExecutionController(manifest=self.product, **made._made_with)
        self.assertEqual((again._config, again._profile), (made._config, made._profile))


class StrategyTests(unittest.TestCase):
    def test_the_name_is_one_of_the_strategies(self):
        self.assertEqual(strategies.NAMES, ("fixed", "controller", "product"))
        self.assertEqual(product_contract().STRATEGY, "product")
        self.assertIs(strategies.load({"strategy": {"name": "product"}}), strategies.product)
        # A job saved without a strategy, and the two names there were, load what they loaded.
        for config, name in (({}, "fixed"), ({"strategy": {"name": "fixed"}}, "fixed"),
                             ({"strategy": {"name": "controller"}}, "controller")):
            self.assertEqual(strategies.load(config).__name__, "nanolize.strategies." + name)

    def test_its_setting_is_the_name_and_the_parallel_mode(self):
        self.assertEqual(strategies.normalize("product"), {"name": "product"})
        self.assertEqual(strategies.normalize("product", {"parallel": {"enabled": True}}, ("claude",))["parallel"]["enabled"],
                         True)  # whatever the job's runner: no controller agent is started for it
        with self.assertRaisesRegex(ValueError, "strategy product takes of it only parallel"):
            strategies.normalize("product", {"max_rounds": 3})
        with self.assertRaisesRegex(ValueError, "strategy must be one of: fixed, controller, product"):
            strategies.normalize("products")
        self.assertEqual(strategies.public_summary({"strategy": {"name": "product"}}, []), {"name": "product"})

    def test_the_fixed_and_the_controller_settings_are_what_they_were(self):
        self.assertEqual(strategies.normalize("fixed"), {"name": "fixed"})
        with self.assertRaisesRegex(ValueError, "^controller_policy applies only to strategy controller$"):
            strategies.normalize("fixed", {"max_rounds": 3})
        self.assertEqual(strategies.normalize("controller", {"runner_argv": RUNNER})["name"], "controller")


if __name__ == "__main__":
    unittest.main()
