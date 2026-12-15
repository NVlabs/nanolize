# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Preflight only. All executables are inert synthetic headers and are never run."""
import json
import os
import stat
import struct
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from nanolize import confinement, dependencies
from nanolize.runners import _claude_seatbelt as native
from nanolize.runners import _claude_session as session


@unittest.skipUnless(os.name == "posix", "Seatbelt admission needs POSIX file identities")
class AdmissionTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.work = self.directory(self.root / "job" / "café [one]")
        self.dep = self.directory(self.root / "dependency")
        self.hidden = self.directory(self.root / "private")
        self.original = self.hidden / "original"
        self.original.write_text("hidden")
        self.data = self.dep / "data"
        self.data.write_text("read only")
        self.bin = self.directory(self.root / "tools")
        self.cli = self.binary(self.bin / "claude")
        self.python = self.binary(self.bin / "python")
        self.settings = self.root / "settings.json"
        self.config = {"sandbox": "seatbelt", "hide": [str(self.hidden)], "expose": [str(self.dep)]}
        self.home = self.directory(self.root / "account")
        self.enterContext(patch.dict(os.environ, {"HOME": str(self.home), "PATH": str(self.bin)}, clear=True))
        self.enterContext(patch.object(sys, "executable", str(self.python)))
        self.enterContext(patch.object(tempfile, "tempdir", str(self.directory(self.root / "scratch"))))
        self.adapters = session.private()
        self.layout = {name: self.directory(self.adapters / "attempt" / name) for name in ("home", "tmp")}
        self.layout["home"].parent.chmod(0o700)

    def directory(self, path):
        path.mkdir(mode=0o700, parents=True)
        return path

    def binary(self, path):
        path.write_bytes(struct.pack("<8I", 0xfeedfacf, 0x0100000c, 0, 2, 1, 8, 0, 0) + bytes(8))
        path.chmod(0o755)
        return path

    def admit(self, adapter="author", **kwargs):
        self.settings.write_text(json.dumps(self.config))
        return native._admit(self.settings, adapter, self.work, self.layout, **kwargs)

    def test_clean_workspace_and_read_only_grants(self):
        (self.work / "text").write_text("visible")
        (self.work / "local").symlink_to("text")
        (self.work / "external").symlink_to(self.data)
        self.config["hide"].append(str(self.root / "job"))
        self.config["expose"].append(str(self.dep))
        self.config["path"] = [str(self.dep)]
        paths, stamps = self.admit()
        self.assertEqual(paths.workspace, self.work)
        self.assertTrue(paths.writable)
        self.assertIn(self.cli, stamps)
        self.assertIn(self.data.parent, stamps)
        native._recheck(stamps)
        self.assertFalse(self.admit("controller")[0].writable)
        handoff = self.directory(self.adapters / "answer-1")
        self.assertEqual(self.admit("role", handoff=handoff)[0].handoff, handoff)

    def test_phase_two_alias_read_protected(self):
        os.link(self.original, self.work / "alias-read-protected")
        with self.assertRaisesRegex(session.Refused, "link"):
            self.admit()
        self.assertEqual(self.original.read_text(), "hidden")

    def test_admission_never_enables_execution(self):
        paths, _ = self.admit()
        settings = session.load(self.settings, "author")
        with patch.object(native, "program", return_value="/usr/bin/sandbox-exec"), \
                patch.object(session, "sandbox") as sandbox, self.assertRaisesRegex(session.Refused, "incomplete"):
            session.prepare(settings, "author", self.work, {"claude": str(paths.cli)})
        sandbox.assert_not_called()

    def test_phase_two_alias_append_dependency(self):
        os.link(self.data, self.work / "alias-append-dependency")
        with self.assertRaisesRegex(session.Refused, "link"):
            self.admit()
        self.assertEqual(self.data.read_text(), "read only")

    def test_no_exemptions_for_caches_controller_read_only_files_or_session_roots(self):
        for root in (self.directory(self.work / "__pycache__"), self.dep, *self.layout.values()):
            with self.subTest(root=root):
                os.link(self.original, root / ".linked")
                with self.assertRaisesRegex(session.Refused, "link"):
                    self.admit("controller")
                (root / ".linked").unlink()
        self.config["expose"] = [str(self.data)]
        os.link(self.data, self.hidden / "alias")
        with self.assertRaisesRegex(session.Refused, "link"):
            self.admit()

    def test_no_broad_ambiguous_or_protected_grant(self):
        for path in (self.hidden, self.original, self.root, self.work, self.settings, self.home,
                     self.home / ".ssh", self.adapters, self.layout["home"], self.root / "absent"):
            with self.subTest(path=path), self.assertRaises(session.Refused):
                self.admit(shown=(path,))
        for name in ("hide", "record_dir"):
            self.config[name] = [str(self.work / "secret")] if name == "hide" else str(self.dep / "log")
            with self.assertRaises(session.Refused):
                self.admit()
            self.config.pop(name)
        with self.assertRaises(session.Refused):
            self.admit(covered=(self.dep,))

    def test_a_private_ancestor_requires_an_explicit_workspace_exception(self):
        os.environ.update(confinement.told([self.work.parent]))
        with self.assertRaises(session.Refused):
            self.admit()
        self.admit(workspace_parent=self.work.parent)
        os.environ.update(confinement.told([self.work.parent, self.work / "hidden"]))
        with self.assertRaises(session.Refused):
            self.admit(workspace_parent=self.work.parent)
        os.environ[confinement.PRIVATE_JSON] = "bad"
        with self.assertRaises(session.Refused):
            self.admit()
        del os.environ[confinement.PRIVATE_JSON]
        os.environ[confinement.PRIVATE] = str(self.dep)
        with self.assertRaises(session.Refused):
            self.admit()

    def test_symlink_roots_links_outside_grants_and_cycles_refuse(self):
        alias = self.root / "alias"
        alias.symlink_to(self.dep)
        with self.assertRaises(session.Refused):
            self.admit(shown=(alias,))
        for path, target in ((self.work / "link", self.original), (self.dep / "link", self.work),
                             (self.work / "link", "absent"), (self.work / "link", "link")):
            path.symlink_to(target)
            with self.subTest(target=target), self.assertRaises(session.Refused):
                self.admit()
            path.unlink()
        self.config["expose"] = [str(self.hidden / ".." / self.dep.name)]
        with self.assertRaises(session.Refused):
            self.admit()

    def test_aliases_cannot_reopen_protected_paths(self):
        for name in ("CAFÉ [ONE]", "cafe\u0301 [one]"):
            self.config["hide"] = [str(self.work.with_name(name))]
            with self.assertRaises(session.Refused):
                self.admit()
        if sys.platform == "darwin":
            alias = Path(self.enterContext(tempfile.TemporaryDirectory(dir="/tmp")))
            physical = Path("/private/tmp") / alias.name
            self.assertTrue(alias.samefile(physical))
            self.config["hide"] = [str(alias)]
            with self.assertRaises(session.Refused):
                self.admit(shown=(physical,))
            self.config["hide"] = []
            self.assertIn(physical, self.admit(shown=(alias,))[0].shown)

    def test_session_storage_is_private_and_separate(self):
        for home in (self.work, self.layout["tmp"], self.directory(self.adapters / "other")):
            with patch.dict(self.layout, home=home), self.assertRaises(session.Refused):
                self.admit()
        self.layout["home"].chmod(0o755)
        with self.assertRaises(session.Refused):
            self.admit()
        self.layout["home"].chmod(0o700)
        for handoff in (None, self.work, self.layout["home"], self.layout["home"].parent):
            with self.assertRaises(session.Refused):
                self.admit("role", handoff=handoff)
        with self.assertRaises(session.Refused):
            self.admit(covered=(self.adapters,))

    def test_no_mapped_dependencies_or_untrusted_search_path(self):
        for value in ("", "null", "{}", "not json", '[["/src","/dest"]]'):
            with patch.dict(os.environ, {dependencies.SESSION: value}), self.assertRaises(session.Refused):
                self.admit()
        with patch.dict(os.environ, {dependencies.SESSION: "[]"}):
            self.admit()
        self.config["author"] = {"path": [str(self.work)]}
        with self.assertRaises(session.Refused):
            self.admit()

    def test_explicit_author_dependencies_require_a_complete_scan(self):
        self.config["expose"] = []
        self.config["author"] = {"dependencies": str(self.dep), "base_python": str(self.python),
                                 "forbidden_in_dependencies": ["project"]}
        self.assertIn(self.dep, self.admit()[0].shown)
        for name in ("project", "sitecustomize.py", "usercustomize.py"):
            (self.dep / name).touch()
            with self.subTest(name=name), self.assertRaises(session.Refused):
                self.admit()
            (self.dep / name).unlink()
        outside = self.directory(self.root / "unapproved")
        (self.dep / "package").symlink_to(outside)
        with self.assertRaises(session.Refused):
            self.admit()
        self.config["expose"] = [str(outside)]
        self.admit()
        os.link(self.original, outside / "unexpected")
        with self.assertRaises(session.Refused):
            self.admit()

    def test_prompt_prefix_and_settings_cannot_come_from_the_workspace(self):
        prefix = self.work / "prefix"
        prefix.touch()
        self.config["author"] = {"prompt_prefix": [str(prefix)]}
        with self.assertRaises(session.Refused):
            self.admit()
        self.config.pop("author")
        self.settings = self.work / "settings.json"
        with self.assertRaises(session.Refused):
            self.admit()

    def test_scan_errors_special_entries_and_expired_budget_refuse(self):
        with patch.object(os, "scandir", side_effect=PermissionError), self.assertRaises(session.Refused):
            self.admit()
        with self.assertRaisesRegex(session.Refused, "deadline"):
            self.admit(deadline=time.monotonic() - 1)
        self.data.chmod(0)
        with self.assertRaises(session.Refused):
            self.admit()
        self.data.chmod(0o600)
        os.mkfifo(self.work / "pipe")
        with self.assertRaises(session.Refused):
            self.admit()

    def test_changed_directory_during_scan_and_filesystem_crossing(self):
        original = os.scandir

        def changed(fd):
            iterator = original(fd)
            (self.work / "added").touch()
            return iterator

        with patch.object(os, "scandir", changed), self.assertRaises(session.Refused):
            self.admit()
        real_stat = os.stat

        def mounted(name, *args, **kwargs):
            info = real_stat(name, *args, **kwargs)
            if name == "data" and kwargs.get("dir_fd") is not None:
                values = list(info)
                values[stat.ST_DEV] += 1
                return os.stat_result(values)
            return info

        with patch.object(os, "stat", mounted), self.assertRaises(session.Refused):
            self.admit()

    def test_symlink_swap_during_inspection_is_refused(self):
        link = self.work / "link"
        link.symlink_to(self.data)
        original = os.readlink

        def swap(path, *args, **kwargs):
            target = original(path, *args, **kwargs)
            if path == "link" and kwargs.get("dir_fd") is not None:
                link.unlink()
                link.symlink_to(self.original)
            return target

        with patch.object(os, "readlink", swap), self.assertRaises(session.Refused):
            self.admit()

    def test_replacement_of_root_or_executable_after_admission(self):
        for path in (self.work, self.cli, self.settings):
            _, stamps = self.admit()
            path.rename(path.with_suffix(".old"))
            self.directory(path) if path == self.work else self.binary(path)
            with self.assertRaises(session.Refused):
                native._recheck(stamps)

    def test_owner_install_link_and_universal_executable(self):
        target = self.directory(self.root / "Cellar") / "claude"
        payload = self.cli.read_bytes()
        target.write_bytes(struct.pack(">7I", 0xcafebabe, 1, 0x0100000c, 0, 32, len(payload), 2) + bytes(4) + payload)
        target.chmod(0o755)
        self.cli.unlink()
        self.cli.symlink_to("../Cellar/claude")
        paths, stamps = self.admit()
        self.assertEqual(paths.cli_real, target)
        self.cli.unlink()
        self.cli.symlink_to(self.python)
        with self.assertRaises(session.Refused):
            native._recheck(stamps)

    def test_untrusted_executable_or_ancestor_refuses(self):
        for path, mode in ((self.cli, 0o775), (self.python, 0o644), (self.bin, 0o777), (self.bin, 0o775)):
            old = path.stat().st_mode
            path.chmod(mode)
            with self.subTest(path=path), self.assertRaises(session.Refused):
                self.admit()
            path.chmod(old)
        for data in (b"#!/bin/sh\n", b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe" + bytes(32)):
            self.cli.write_bytes(data)
            with self.assertRaises(session.Refused):
                self.admit()

    def test_only_administrator_group_install_directories_get_the_brew_exception(self):
        info = SimpleNamespace(st_uid=os.getuid(), st_gid=80, st_mode=stat.S_IFDIR | 0o775)
        with patch.object(sys, "platform", "darwin"), patch("grp.getgrnam", return_value=SimpleNamespace(gr_gid=80)):
            for path in (Path("/opt/homebrew/bin"), Path("/usr/local/Cellar/python")):
                native._trusted(path, info)
                with self.assertRaises(session.Refused):
                    native._trusted(path, SimpleNamespace(**{**vars(info), "st_gid": 81}))
                with self.assertRaises(session.Refused):
                    native._trusted(path, SimpleNamespace(**{**vars(info), "st_uid": os.getuid() + 1}))
                with self.assertRaises(session.Refused):
                    native._trusted(path / "claude", SimpleNamespace(**{**vars(info), "st_mode": stat.S_IFREG | 0o775}))
            with self.assertRaises(session.Refused):
                native._trusted(self.bin, info)

    def test_workspace_cannot_supply_cli_interpreter_or_base_python(self):
        fake = self.binary(self.work / "claude")
        for search in ("", ".", str(self.work) + os.pathsep + str(self.bin)):
            with patch.dict(os.environ, PATH=search), self.assertRaises(session.Refused):
                self.admit()
        with patch.object(sys, "executable", str(fake)), self.assertRaises(session.Refused):
            self.admit()
        self.config["author"] = {"base_python": str(fake)}
        with self.assertRaises(session.Refused):
            self.admit()
        self.config.pop("author")
        self.cli.unlink()
        self.cli.symlink_to(fake)
        with self.assertRaises(session.Refused):
            self.admit()
