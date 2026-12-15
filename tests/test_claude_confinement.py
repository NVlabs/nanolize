# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Claude confinement policy and the ordered bubblewrap command, without running an agent."""
import os
import sys
import tempfile
from dataclasses import FrozenInstanceError
from pathlib import Path
from unittest import mock

from test_claude_runners import Scenario

from nanolize import confinement
from nanolize.runners import _claude_session as session
from nanolize.runners import claude_author, claude_controller, claude_role


class BubblewrapTests(Scenario):
    def setUp(self):
        super().setUp()
        self.enterContext(mock.patch.dict(os.environ, self.environment, clear=True))
        self.enterContext(mock.patch.dict(session._LODGED, clear=True))
        self.scratch = self.top / "scratch"
        self.scratch.mkdir()
        self.enterContext(mock.patch.object(tempfile, "tempdir", str(self.scratch)))
        self.enterContext(mock.patch.multiple(confinement, TEMPORARY=(), SERVICES=(), SOCKETS=str(self.top / "bus-%d")))
        self.enterContext(mock.patch.object(session, "processes", return_value="own"))
        self.device = self.top / "gpu"
        self.device.touch()
        self.enterContext(mock.patch.object(session, "DEVICES", (str(self.device),)))

    def test_mount_order_for_each_adapter(self):
        root = self.top / "study"
        workspace, exposed, shown = root / "work", root / "env", root / "env" / "dep"
        hidden, records = self.top / "checks", self.top / "records"
        hidden.touch()
        for directory in (workspace, shown, self.home / ".ssh", self.home / "tools"):
            directory.mkdir(parents=True)
        handoff = session.private() / "answer"
        handoff.mkdir()
        os.environ.update(confinement.told([hidden]))
        self.settings(hide=[str(root)], expose=[str(exposed), "~/tools"], record_dir=str(records))
        for adapter, options in (("author", {"shown": [shown]}),
                                 ("controller", {"writable": False, "covered": [self.run]}),
                                 ("role", {"handoff": handoff, "covered": [self.run], "devices": True})):
            with self.subTest(adapter=adapter):
                actual = session.sandbox(session.load(self.file, adapter), workspace, self.found, **options)
                # Later mounts reopen only the chosen subtrees. Remounts must come last.
                expected = [self.bin / "bwrap", "--ro-bind", "/", "/", "--dev", "/dev"]
                if adapter == "role":
                    expected += ["--dev-bind", self.device, self.device]
                expected += ["--unshare-pid", "--proc", "/proc", "--unshare-ipc", "--tmpfs", "/tmp",
                             "--tmpfs", self.scratch, "--ro-bind", os.devnull, hidden, "--tmpfs", records]
                if adapter != "author":
                    expected += ["--tmpfs", self.run]
                expected += ["--tmpfs", root, "--tmpfs", self.home / ".ssh", "--bind", session.lodging(), session.home(),
                             "--ro-bind", self.home / "tools", self.home / "tools", "--ro-bind", exposed, exposed]
                if adapter == "author":
                    expected += ["--ro-bind", shown, shown]
                expected += ["--ro-bind", self.home / "tools", session.home() / "tools",
                             "--ro-bind" if adapter == "controller" else "--bind", workspace, workspace]
                if adapter == "role":
                    expected += ["--bind", handoff, handoff]
                expected += ["--remount-ro", records]
                if adapter != "author":
                    expected += ["--remount-ro", self.run]
                expected += ["--remount-ro", root, "--remount-ro", self.home / ".ssh",
                             "--chdir", workspace, "--die-with-parent"]
                self.assertEqual(actual, list(map(str, expected)))

    def test_reopened_workspace_and_handoff_are_not_remounted_read_only(self):
        alias = self.top / "answer-link"
        alias.symlink_to(self.run)
        self.settings(hide=[str(self.workspace), str(self.run)])
        command = session.sandbox(session.load(self.file), self.workspace, self.found, handoff=alias)
        self.assertEqual(command[-9:], ["--bind", str(self.workspace), str(self.workspace),
                                        "--bind", str(alias), str(alias), "--chdir", str(self.workspace), "--die-with-parent"])
        self.assertNotIn("--remount-ro", command)

    def test_hidden_child_still_protects_its_parent_inside_a_hidden_tree(self):
        secret = self.workspace / "private"
        self.settings(hide=[str(self.top), str(secret)], expose=[str(self.workspace)])
        with self.assertRaisesRegex(session.Refused, "hidden from it"):
            session.sandbox(session.load(self.file), self.workspace, self.found)
        self.settings(hide=[str(self.top), str(secret)])
        with self.assertRaisesRegex(session.Refused, "cannot lie inside a workspace"):
            session.sandbox(session.load(self.file), self.workspace, self.found)

    def test_invalid_private_paths_precede_record_creation_and_exposure_checks(self):
        records = self.top / "records"
        self.settings(record_dir=str(records), expose=[str(self.top / "missing")])
        os.environ[session.PRIVATE_JSON] = '["relative"]'
        with self.assertRaisesRegex(session.Refused, session.PRIVATE_JSON):
            session.sandbox(session.load(self.file), self.workspace, self.found)
        self.assertFalse(records.exists())
        del os.environ[session.PRIVATE_JSON]
        with self.assertRaisesRegex(session.Refused, "expose names a path that does not exist"):
            session.sandbox(session.load(self.file), self.workspace, self.found)
        self.assertTrue(records.is_dir())


class PolicyTests(Scenario):
    def setUp(self):
        super().setUp()
        self.enterContext(mock.patch.dict(os.environ, self.environment, clear=True))
        self.enterContext(mock.patch.dict(session._LODGED, clear=True))
        self.enterContext(mock.patch.object(tempfile, "tempdir", str(self.top)))

    def test_paths_keep_sources_order_and_canonical_targets(self):
        original, state = self.top / "original", self.top / "state"
        alias = self.top / "alias"
        alias.symlink_to(self.bin)
        handoff = self.top / "handoff"
        handoff.symlink_to(self.run)
        os.environ.update(confinement.told([state, original]))
        self.settings(hide=[str(original), str(original)], expose=[str(self.bin), str(self.bin)],
                      record_dir=str(self.top / "records"))
        found = {**self.found, "claude": str(alias / "claude")}
        paths = session._paths_for_session(session.load(self.file), self.workspace, found, writable=False,
                                           covered=[state, self.run], shown=[alias], handoff=handoff, devices=True)
        self.assertEqual(paths.workspace, self.workspace)
        self.assertFalse(paths.writable)
        self.assertTrue(paths.devices)
        self.assertEqual(paths.hidden, (original, original, state))
        self.assertEqual(paths.private, (state, original))
        self.assertEqual(paths.covered, (state, self.run))
        self.assertIn(self.home / ".ssh", paths.kept)
        self.assertEqual(paths.temporary, tuple(confinement.temporary()))
        self.assertEqual(paths.records, self.top / "records")
        self.assertEqual(paths.adapters, session.private().resolve())
        self.assertEqual(paths.exposed, (self.bin, self.bin))
        self.assertEqual(paths.shown, (self.bin,))
        self.assertEqual(paths.handoff, self.run)
        self.assertEqual(paths.cli, alias / "claude")
        self.assertEqual(paths.cli_real, self.bin / "claude")
        self.assertEqual(paths.interpreter, Path(sys.executable).resolve())
        with self.assertRaises(FrozenInstanceError):
            paths.writable = True

    def test_prepare_builds_once_and_preserves_each_attempt(self):
        settings = session.load(self.file, "author")
        first = self.workspace / ".venv" / "bin"
        with mock.patch.object(session, "sandbox", wraps=session.sandbox) as prefix, \
                mock.patch.object(session, "environment", wraps=session.environment) as env, \
                mock.patch.object(session, "run", side_effect=[(1, False), (124, True)]) as run:
            invoke = session.prepare(settings, "author", self.workspace, self.found, first=[first], shown=[self.bin])
            run.assert_not_called()
            self.assertEqual(invoke("one", self.run / "first", None), (1, False, None))
            self.assertEqual(invoke("two", self.run / "second", 5, grace=2), (124, True, None))
            prefix.assert_called_once()
            env.assert_called_once()
            one, two = run.call_args_list
            self.assertIs(one.args[0], two.args[0])
            self.assertIs(one.kwargs["env"], two.kwargs["env"])
            self.assertEqual(one.args[0][0], self.found["bwrap"])
            self.assertIn(self.found["claude"], one.args[0])
            self.assertEqual(one.kwargs["env"]["PATH"].split(os.pathsep)[0], str(first))
            self.assertEqual(one.args[1:], (self.workspace, "one", self.run / "first", None))
            self.assertEqual(two.args[1:], (self.workspace, "two", self.run / "second", 5))
            self.assertEqual((one.kwargs["grace"], two.kwargs["grace"]), (20, 2))

    def test_only_explicit_none_runs_without_a_prefix(self):
        self.settings(sandbox="none")
        with mock.patch.object(session, "_paths_for_session", side_effect=AssertionError), \
                mock.patch.object(session, "run", return_value=(0, False)) as run:
            invoke = session.prepare(session.load(self.file), "role", self.workspace, self.found)
            self.assertEqual(invoke("answer", self.run / "events", 10), (0, False, None))
            self.assertEqual(run.call_args.args[0][0], self.found["claude"])
        self.settings()
        with mock.patch.object(session, "sandbox", return_value=[]), self.assertRaises(session.Refused):
            session.prepare(session.load(self.file), "role", self.workspace, self.found)

    def test_prepare_refuses_unavailable_modes_before_legacy_setup(self):
        settings = session.load(self.file)
        with mock.patch.object(session, "sandbox") as prefix, mock.patch.object(session, "command") as command, \
                mock.patch.object(session, "environment") as env, mock.patch.object(session, "run") as run:
            for mode in ("seatbelt", "unknown", None):
                with self.subTest(mode=mode), self.assertRaises(session.Refused):
                    session.prepare({**settings, "sandbox": mode}, "controller", self.workspace, self.found, writable=False)
            for function in (prefix, command, env, run):
                function.assert_not_called()

    def test_no_legacy_backend_takes_responsibility_for_reading_the_answer(self):
        reader = mock.Mock()
        for mode in ("bwrap", "none"):
            self.settings(sandbox=mode)
            with self.subTest(mode=mode), self.assertRaisesRegex(session.Refused, "reading an answer"):
                session.prepare(session.load(self.file), "role", self.workspace, self.found, read_answer=reader)
        reader.assert_not_called()

    def test_each_adapter_prepares_its_own_permissions_and_propagates_refusal(self):
        settings = session.load(self.file)
        self.enterContext(mock.patch.object(Path, "cwd", return_value=self.workspace))
        self.enterContext(mock.patch.object(claude_author, "_environment", return_value=([self.bin], self.bin)))
        self.enterContext(mock.patch.object(claude_author, "_require_interpreter"))
        prepare = self.enterContext(mock.patch.object(session, "prepare", side_effect=session.Refused("stop here")))
        with self.assertRaisesRegex(session.Refused, "stop here"):
            claude_author._call(settings)
        with self.assertRaisesRegex(session.Refused, "stop here"):
            claude_controller._call(settings, self.result, self.schema)
        with self.assertRaisesRegex(session.Refused, "stop here"):
            claude_role._call(settings, self.result, self.schema)
        handoff = prepare.call_args.kwargs["handoff"]
        self.assertEqual(prepare.call_args_list, [
            mock.call(settings, "author", self.workspace, self.found, shown=[self.bin], first=[self.bin]),
            mock.call(settings, "controller", self.workspace, self.found, writable=False, covered=[self.run]),
            mock.call(settings, "role", self.workspace, self.found, handoff=handoff, covered=[self.run], devices=True)])
        self.assertEqual(handoff.parent, session.private())
        self.assertFalse(handoff.exists())
