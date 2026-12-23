# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Controller preparation with synthetic frozen inputs and no agent."""
import json
import os
import stat
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import test_knowledge

from nanolize import knowledge, runners
from nanolize.job_tools import history
from nanolize.strategies import controller


@unittest.skipUnless(os.name == "posix", "Seatbelt planning needs POSIX file identities")
class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        fixture = test_knowledge.KnowledgeTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.job = fixture.root.resolve()
        self.package = history.knowledge_directory(self.job)
        self.package.parent.mkdir(parents=True)
        knowledge.write_knowledge_package(knowledge.compile_knowledge(fixture.plan()), self.package)
        self.settings = self.job / "settings.json"
        self.settings.write_text('{"controller":{"sandbox":"seatbelt"}}')
        self.argv = [sys.executable, "-P", "-m", "nanolize.runners.claude_controller", "--settings", str(self.settings)]
        self.state = SimpleNamespace(job_dir=self.job, config={"strategy": {"runner_argv": self.argv}}, history=[])
        self.enterContext(patch("nanolize.controller_memory.feedback", return_value=None))
        self.enterContext(patch.object(controller, "_context", return_value={"last_results": []}))

    def workspace(self, name):
        path = self.job / name
        path.mkdir(mode=0o700)
        controller._workspace(self.state, path, None, 1, 60)
        return path / "knowledge"

    def test_only_an_unambiguous_controller_is_planned(self):
        self.assertEqual(runners.claude_backend(self.argv), "seatbelt")
        self.assertEqual(runners.claude_backend([*self.argv[:4], "--settings=" + str(self.settings)]), "seatbelt")
        self.assertEqual(runners.claude_backend([self.argv[0], "-Pm", *self.argv[3:], "result", "schema"]), "seatbelt")
        self.assertIsNone(runners.claude_backend(self.argv, adapter="role"))
        self.assertEqual(runners.claude_backend([*self.argv[:3], "nanolize.runners.claude_role", *self.argv[4:]]), "bwrap")
        for argv in ([*self.argv, *self.argv[4:]], [*self.argv[:4], "--set", str(self.settings)],
                     [*self.argv[:5], "relative"], [*self.argv[:3], "nanolize.runners.pi_controller", *self.argv[4:]],
                     [self.argv[0], *self.argv[2:]], [*self.argv[:5], str(self.job / "absent")]):
            with self.subTest(argv=argv):
                self.assertIsNone(runners.claude_backend(argv))
        for text in ('{"sandbox":"none","sandbox":"seatbelt"}', '{"sandbox":null}', '[]', 'broken'):
            self.settings.write_text(text)
            self.assertIsNone(runners.claude_backend(self.argv))

    def test_redirected_or_writable_settings_are_unknown(self):
        alias = self.job / "alias"
        alias.symlink_to(self.settings)
        self.assertIsNone(runners.claude_backend([*self.argv[:5], str(alias)]))
        self.settings.chmod(0o666)
        self.assertIsNone(runners.claude_backend(self.argv))
        self.settings.chmod(0o600)
        os.link(self.settings, self.job / "alias2")
        self.assertIsNone(runners.claude_backend(self.argv))

    def test_same_record_bytes_distinct_inodes_and_legacy_links(self):
        self.settings.write_text('{"sandbox":"seatbelt","controller":{"sandbox":"bwrap"}}')
        legacy = self.workspace("legacy")
        self.assertGreater((legacy / "core.json").stat().st_nlink, 1)
        self.settings.write_text('{"sandbox":"seatbelt"}')
        first, second = self.workspace("one"), self.workspace("two")
        self.assertEqual(sorted(p.name for p in first.iterdir()), sorted(p.name for p in legacy.iterdir()))
        for file in first.iterdir():
            source, other = legacy / file.name, second / file.name
            self.assertEqual(file.read_bytes(), source.read_bytes())
            self.assertEqual(file.stat().st_nlink, 1)
            self.assertFalse(file.samefile(source) or file.samefile(other))
            if file.name != "index.json":
                self.assertEqual(stat.S_IMODE(file.stat().st_mode), 0o400)
        self.assertEqual(stat.S_IMODE(first.stat().st_mode), 0o700)
        self.assertEqual(list(first.parent.glob(".knowledge-*")), [])

    def test_cache_contents_never_authorize_native_records(self):
        cache, _ = controller._records(self.job)
        entry = cache / "core.json"
        entry.unlink()
        entry.symlink_to(self.settings)
        self.assertEqual(json.loads((self.workspace("round") / "core.json").read_text())["capability"]["id"], "core")

    def test_a_linked_frozen_source_is_refused(self):
        os.link(self.package / "contracts.jsonl", self.job / "other")
        with self.assertRaises(ValueError):
            self.workspace("bad")
        self.assertEqual(list((self.job / "bad").iterdir()), [])

    def test_contract_is_independent_and_rejects_redirects(self):
        contract = self.package.parent / "contract.json"
        contract.write_text('{"synthetic":true}')
        copy = self.workspace("first").parent / contract.name
        self.assertEqual(copy.read_bytes(), contract.read_bytes())
        self.assertFalse(copy.samefile(contract))
        contract.unlink()
        contract.symlink_to(self.settings)
        with self.assertRaises(ValueError):
            self.workspace("second")

    def test_native_snapshot_never_exempts_a_cache_identity(self):
        cache, _ = controller._records(self.job)
        workspace = self.workspace("one").parent
        controller._snapshot(self.job, workspace, independent=True)
        os.link(cache / "core.json", workspace / "unexpected")
        with self.assertRaises(ValueError):
            controller._snapshot(self.job, workspace, independent=True)

    def test_staging_is_removed_on_failure_or_cancellation(self):
        for i, error in enumerate((OSError, KeyboardInterrupt)):
            with self.subTest(error=error), patch.object(os, "fchmod", side_effect=error):
                with self.assertRaises(error):
                    self.workspace(str(i))
                self.assertEqual(list((self.job / str(i)).iterdir()), [])
