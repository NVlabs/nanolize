# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Claude's Seatbelt selection and startup refusals. No native launcher or model is run."""
import io
import os
import stat
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from test_claude_runners import Scenario

from nanolize.runners import _agy_session, _pi_session
from nanolize.runners import _claude_seatbelt as seatbelt
from nanolize.runners import _claude_session as session


class SelectionTests(Scenario):
    def test_only_claude_accepts_seatbelt_globally_and_per_adapter(self):
        for block in (None, "author", "controller", "role"):
            with self.subTest(block=block):
                choice = {"sandbox": "seatbelt"}
                self.settings(**({block: choice} if block else choice))
                for adapter in ("author", "controller", "role"):
                    expected = "seatbelt" if block in (None, adapter) else "bwrap"
                    self.assertEqual(session.load(self.file, adapter)["sandbox"], expected)
                for other in (_pi_session, _agy_session):
                    with self.assertRaisesRegex(other.Refused, 'sandbox must be "bwrap" or "none"'):
                        other.load(self.file, "author")

    def test_a_repeated_key_cannot_discard_a_seatbelt_selection(self):
        for text in ('{"sandbox":"seatbelt","sandbox":"none"}',
                     '{"role":{"sandbox":"seatbelt","sandbox":"none"}}',
                     '{"role":{"sandbox":"seatbelt"},"role":{"sandbox":"none"}}'):
            with self.subTest(text=text):
                self.file.write_text(text)
                with self.assertRaisesRegex(session.Refused, "duplicate"):
                    session.load(self.file, "role")

    def test_bubblewrap_remains_the_default_on_linux_and_macos(self):
        with mock.patch.dict(os.environ, self.environment), mock.patch.object(seatbelt, "program") as check:
            for platform in ("linux", "darwin"):
                with self.subTest(platform=platform), mock.patch.object(sys, "platform", platform):
                    settings = session.load(self.file, "author")
                    self.assertEqual(settings["sandbox"], "bwrap")
                    self.assertEqual(session.programs(settings), self.found)
            check.assert_not_called()

    def test_legacy_overrides_do_not_check_for_a_native_launcher(self):
        self.settings(sandbox="seatbelt", author={"sandbox": "bwrap"}, role={"sandbox": "none"})
        with mock.patch.dict(os.environ, self.environment), mock.patch.object(seatbelt, "program") as check, \
                mock.patch.object(sys, "stderr", new_callable=io.StringIO) as warning:
            self.assertEqual(session.programs(session.load(self.file, "author")), self.found)
            self.assertEqual(warning.getvalue(), "")
            self.assertEqual(session.programs(session.load(self.file, "role")), self.found)
            self.assertIn("runs without a sandbox", warning.getvalue())
            check.assert_not_called()

    def test_all_three_adapters_refuse_before_starting_any_session(self):
        self.settings(sandbox="seatbelt")
        for adapter in (self.author, self.controller, self.role):
            with self.subTest(adapter=adapter.__name__):
                code, events, stderr = adapter()
                self.assertEqual(code, session.REFUSED)
                event, = events
                self.assertEqual(event["type"], "error")
                self.assertIn("Seatbelt", event["message"])
                self.assertNotIn("runs without a sandbox", stderr)
        self.assertEqual(self.sessions(), [])
        self.assertEqual(self.sandboxes(), [])

    def test_even_a_present_launcher_cannot_start_an_incomplete_backend(self):
        self.settings(sandbox="seatbelt")
        settings = session.load(self.file, "role")
        with mock.patch.object(seatbelt, "program", return_value="/usr/bin/sandbox-exec") as check, \
                mock.patch.object(session.shutil, "which") as lookup, mock.patch.object(session, "login") as login:
            with self.assertRaisesRegex(session.Refused, "incomplete"):
                session.programs(settings)
            check.assert_called_once_with()
            lookup.assert_not_called()
            for function, args in ((session.sandbox, (self.workspace, self.found)),
                                   (session.environment, ("role", self.workspace)),
                                   (session.command, ("Read", self.found)), (session.apart, (self.found,))):
                with self.subTest(function=function.__name__), self.assertRaises(session.Refused):
                    function(settings, *args)
            self.assertEqual(login.mock_calls, [])


class LauncherTests(unittest.TestCase):
    def test_missing_backend_module_is_a_refusal(self):
        with mock.patch.dict(sys.modules, {seatbelt.__name__: None}):
            with self.assertRaisesRegex(session.Refused, "Seatbelt backend is unavailable"):
                session.programs({"sandbox": "seatbelt"})

    def test_only_darwin_checks_the_system_launcher(self):
        with mock.patch.object(sys, "platform", "linux"), mock.patch.object(os, "lstat") as check:
            with self.assertRaisesRegex(session.Refused, "macOS"):
                session.programs({"sandbox": "seatbelt"})
            check.assert_not_called()

    def test_missing_or_inaccessible_launcher_is_a_refusal(self):
        for error in (FileNotFoundError, PermissionError):
            with self.subTest(error=error), mock.patch.object(sys, "platform", "darwin"), \
                    mock.patch.object(os, "lstat", side_effect=error):
                with self.assertRaisesRegex(session.Refused, "/usr/bin/sandbox-exec"):
                    session.programs({"sandbox": "seatbelt"})

    def test_only_a_trusted_executable_at_the_system_path_is_accepted(self):
        launcher = Path("/usr/bin/sandbox-exec")
        directory = SimpleNamespace(st_mode=stat.S_IFDIR | 0o755, st_uid=0)
        executable = SimpleNamespace(st_mode=stat.S_IFREG | 0o755, st_uid=0)
        files = {**dict.fromkeys(launcher.parents, directory), launcher: executable}
        with mock.patch.object(sys, "platform", "darwin"), mock.patch.dict(os.environ, {"PATH": "/untrusted"}), \
                mock.patch.object(os, "lstat", side_effect=files.__getitem__), mock.patch.object(os, "access") as access:
            access.return_value = True
            self.assertEqual(seatbelt.program(), str(launcher))
            access.assert_called_once_with(launcher, os.X_OK)
            for path, mode, owner in ((launcher, stat.S_IFLNK | 0o755, 0), (launcher, stat.S_IFDIR | 0o755, 0),
                                      (launcher, stat.S_IFREG | 0o775, 0), (launcher, stat.S_IFREG | 0o755, 501),
                                      (launcher.parent, stat.S_IFLNK | 0o755, 0),
                                      (launcher.parent, stat.S_IFDIR | 0o757, 0)):
                with self.subTest(path=path, mode=mode, owner=owner), \
                        mock.patch.dict(files, {path: SimpleNamespace(st_mode=mode, st_uid=owner)}):
                    with self.assertRaises(session.Refused):
                        seatbelt.program()
            access.return_value = False
            with self.assertRaises(session.Refused):
                seatbelt.program()
