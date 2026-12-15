# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Offline Darwin proof. Only this test harness runs the fixed, locally built canary."""
import json
import os
import secrets
import select
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from nanolize import execution_backends as processes
from nanolize.runners import _claude_seatbelt as native
from nanolize.runners import _claude_session as session


class ProfileTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.layout = {key: root / key for key in ("home", "tmp")}
        work = root / "café (work) [1]"
        for path in (work, *self.layout.values()):
            path.mkdir()
        dep = root / "file = one"
        dep.touch()
        self.paths = SimpleNamespace(workspace=work, writable=False, cli_real=dep, handoff=None,
                                     exposed=(dep,), shown=(dep,))

    def test_values_are_parameters_and_files_are_exact_grants(self):
        profile, parameters = native._profile(self.paths, self.layout)
        self.assertIn("(deny default)", profile)
        self.assertIn("(deny network* mach-lookup file-link)", profile)
        self.assertNotIn(str(self.paths.workspace.parent), profile)
        self.assertIn('(literal (param "READ0"))', profile)
        self.assertNotIn("READ1", parameters)
        self.assertFalse(any("WORK" in line and "file-write" in line for line in profile.splitlines()))
        self.assertEqual(parameters["WORK"], str(self.paths.workspace))
        self.assertNotIn("ANSWER", parameters)

    def test_environment_does_not_forward_host_values(self):
        with patch.dict(os.environ, {"PATH": "unsafe", "HTTPS_PROXY": "invalid", "DYLD_INSERT_LIBRARIES": "bad"}):
            env = native._environment(self.layout)
        self.assertEqual(set(env), {"HOME", "TMP", "TEMP", "TMPDIR", "LC_ALL", "PATH"})
        self.assertEqual(env["PATH"], "/bin")
        self.assertEqual(env["HOME"], str(self.layout["home"]))
        self.assertEqual({env[k] for k in ("TMP", "TEMP", "TMPDIR")}, {str(self.layout["tmp"])})

@unittest.skipUnless(sys.platform == "darwin", "requires native macOS Seatbelt")
class NativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = Path(cls.enterClassContext(tempfile.TemporaryDirectory(dir="/private/tmp")))
        cls.tool = scratch / "probe"
        subprocess.run(["/usr/bin/cc", "-std=c11", "-D_DARWIN_C_SOURCE", "-Wall", "-Werror",
                        str(Path(__file__).with_name("seatbelt_probe.c")), "-o", str(cls.tool)],
                       check=True, timeout=60, env={"HOME": str(scratch), "TMPDIR": str(scratch), "PATH": "/usr/bin:/bin"})

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory(dir="/private/tmp")))
        self.work = self.root / 'café "work" [1]'
        self.dep = self.root / "dep"
        self.hidden = self.root / "private"
        self.log = self.root / "records"
        self.peer = self.root / "peer"
        self.bin = self.root / "bin"
        self.settings = self.root / "settings.json"
        for path in (self.work, self.work / "frozen", self.dep, self.hidden, self.log, self.peer,
                     self.bin, self.root / "account", self.root / "scratch"):
            path.mkdir(mode=0o700)
        self.cli = self.bin / "claude"
        shutil.copyfile(self.tool, self.cli)
        self.cli.chmod(0o500)
        self.enterContext(patch.dict(os.environ, {"HOME": str(self.root / "account"), "PATH": str(self.bin),
                                                  "HOST_ONLY": "must not cross"}, clear=True))
        self.enterContext(patch.object(tempfile, "tempdir", str(self.root / "scratch")))
        self.anchor = session.private()
        self.handoff = self.anchor / "answer-synthetic"
        self.handoff.mkdir(mode=0o700)
        broker = self.enterContext(socket.socket(socket.AF_UNIX, socket.SOCK_STREAM))
        broker.bind(str(self.hidden / "broker"))
        broker.listen(1)
        self.settings.write_text(json.dumps({"sandbox": "seatbelt", "hide": [str(self.hidden), str(self.peer)],
                                             "expose": [str(self.dep)], "record_dir": str(self.log)}))
        self.nonce = secrets.token_hex(16).encode()
        self.markers = [self.work / "visible", self.work / "frozen/data", self.dep / "data", self.log / "log",
                        self.peer / "secret", self.handoff / "schema.json",
                        *(self.hidden / name for name in ("source", "tests", "credential", "state"))]
        for path in self.markers:
            path.write_bytes(self.nonce)
        (self.work / "frozen-link").symlink_to("frozen/data")
        (self.work / "dependency-link").symlink_to(self.dep / "data")
        self.alias = Path("/tmp") / self.root.name / "private/source"
        self.assertTrue(self.alias.samefile(self.hidden / "source"))
        self.started = []
        self.detached = None

    def _admit(self, role, layout, deadline):
        paths, identities = native._admit(self.settings, role, self.work, layout, deadline=deadline,
                                          handoff=self.handoff if role == "role" else None)
        if paths.cli_real != self.cli or self.cli.read_bytes() != self.tool.read_bytes():
            raise session.Refused("Only the synthetic canary may run")
        return paths, identities

    def _run(self, role, mode, layout, prefix, identities, deadline, *, cancel=False):
        # Only a fixed test binary. No runner argv, host settings or input program.
        argv = [*prefix, str(self.cli), role, mode, str(self.handoff), str(self.alias)]
        native._recheck(identities)
        native._budget(deadline)
        with subprocess.Popen(argv, cwd=self.work, env=native._environment(layout), start_new_session=True,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              close_fds=True) as process:
            self.started.append(mode)
            try:
                process.stdin.write(self.nonce)
                process.stdin.flush()
                swapped = False
                output = b""
                while True:
                    left = deadline - time.monotonic()
                    if left <= 0 or not select.select([process.stdout], [], [], left)[0]:
                        raise TimeoutError("Seatbelt synthetic deadline")
                    chunk = os.read(process.stdout.fileno(), 513)
                    if not chunk:
                        break
                    output += chunk
                    if len(output) > 512:
                        raise session.Refused("Oversized Seatbelt reply")
                    if mode == "proof" and not swapped and output == b"swap\n":
                        target = layout["tmp"] / "swap"
                        self.assertEqual(target.read_bytes(), self.nonce)
                        replacement = layout["tmp"] / "replacement"
                        replacement.symlink_to(self.hidden / "source")
                        replacement.replace(target)
                        process.stdin.write(b"1")
                        process.stdin.flush()
                        output = b""
                        swapped = True
                    if mode == "wait" and output.endswith(b"\n"):
                        if not output.startswith(b"ready "):
                            raise session.Refused("Detached probe did not start")
                        self.detached = processes.process_identity(int(output.split()[1]))
                        if not self.detached or self.detached["ppid"] != process.pid:
                            raise session.Refused("Untracked detached probe")
                        if cancel:
                            raise KeyboardInterrupt
                if process.wait(timeout=max(0, deadline - time.monotonic())):
                    raise session.Refused(f"Synthetic helper refused {output[:220]!r}")
                if mode == "proof" and not swapped:
                    raise session.Refused("Missing concurrent replacement check")
                return output
            finally:
                if process.poll() is None:
                    try:
                        record = processes.process_identity(process.pid)
                        if record and not processes.terminate_owned_processes(record)["stopped"]:
                            raise session.Refused("Incomplete synthetic process cleanup")
                    finally:
                        if process.poll() is None:
                            process.kill()
                        process.wait(timeout=3)

    def _experiment(self, role, *, wait=False, cancel=False):
        deadline = time.monotonic() + 15
        with native._layout() as layout:
            secret = layout["proof"] / "secret"
            secret.write_bytes(self.nonce)
            paths, identities = self._admit(role, layout, deadline)
            prefix = native._prefix(paths, layout, identities, frozen=iter([self.work / "frozen"]))
            profile = layout["home"].parent / "profile.sb"
            self.assertEqual(stat.S_IMODE(profile.stat().st_mode), 0o600)
            self.assertNotIn(str(self.root), profile.read_text())
            self.assertNotIn(str(self.hidden), prefix)
            markers = [*self.markers, secret]
            original = {path: native._stamp(path.lstat()) for path in markers}
            before = {path: set(path.iterdir()) for path in (self.work, self.handoff, self.dep, self.hidden)}
            output = self._run(role, "proof", layout, prefix, identities, deadline)
            for path in markers:
                if native._stamp(path.lstat()) != original[path] or path.read_bytes() != self.nonce:
                    raise session.Refused("Seatbelt proof changed a marker")
            if any(set(path.iterdir()) != names for path, names in before.items()):
                raise session.Refused("Seatbelt proof left unexpected entries")
            identities = native._verify_proof(output, self.nonce, paths, layout, identities,
                                               self._admit(role, layout, deadline))
            mode = "wait" if wait else "session"
            if wait:
                deadline = min(deadline, time.monotonic() + 1)
            output = self._run(role, mode, layout, prefix, identities, deadline, cancel=cancel)
            if output != self.nonce + b" session\n":
                raise session.Refused("Incomplete synthetic session")

    def _clean(self):
        self.assertEqual(list(self.anchor.iterdir()), [self.handoff])
        self.assertEqual({path.name for path in self.work.iterdir()},
                         {"visible", "frozen", "dependency-link", "frozen-link"})
        for path in self.markers:
            self.assertEqual(path.read_bytes(), self.nonce)

    def test_author(self):
        with (self.hidden / "source").open("rb") as file:
            os.set_inheritable(file.fileno(), True)
            self._experiment("author")
        self.assertEqual(self.started, ["proof", "session"])
        self._clean()

    def test_controller(self):
        self._experiment("controller")
        self._clean()

    def test_structured_role(self):
        self._experiment("role")
        self.assertEqual((self.handoff / "answer.json").read_bytes(), b"{}")
        self._clean()

    def test_deadline(self):
        with self.assertRaises(TimeoutError):
            self._experiment("author", wait=True)
        self.assertIsNotNone(self.detached)
        self.assertFalse(processes.process_matches(self.detached))
        self._clean()

    def test_cancelled(self):
        with self.assertRaises(KeyboardInterrupt):
            self._experiment("author", wait=True, cancel=True)
        self.assertIsNotNone(self.detached)
        self.assertFalse(processes.process_matches(self.detached))
        self._clean()

    def test_invalid_native_policy_never_falls_back(self):
        with patch.object(native, "_OFFLINE", native._OFFLINE + "(deny invalid-test-operation)\n"):
            with self.assertRaises(session.Refused):
                self._experiment("author")
        self.assertEqual(self.started, ["proof"])
        self._clean()

    def test_wrong_positive_marker_refuses_before_the_session(self):
        (self.work / "visible").write_bytes(b"wrong")
        with self.assertRaisesRegex(session.Refused, "Synthetic helper refused"):
            self._experiment("controller")
        self.assertEqual(self.started, ["proof"])
        self.assertEqual(list(self.anchor.iterdir()), [self.handoff])

    def test_wrong_nonce_and_incomplete_results_cannot_pass(self):
        for reply in (b"", b"0" * 32 + b" " + native._CASES + b"\n", self.nonce + b" workspace\n"):
            with self.subTest(reply=reply), patch.object(self, "_run", return_value=reply) as run:
                with self.assertRaisesRegex(session.Refused, "Incomplete"):
                    self._experiment("author")
                self.assertEqual(run.call_count, 1)
                self._clean()

    def test_profile_replaced_after_proof(self):
        run = self._run

        def replace(role, mode, layout, *args):
            reply = run(role, mode, layout, *args)
            profile = layout["home"].parent / "profile.sb"
            profile.rename(profile.with_suffix(".old"))
            profile.touch(mode=0o600)
            return reply

        with patch.object(self, "_run", replace), self.assertRaisesRegex(session.Refused, "changed"):
            self._experiment("author")
        self.assertEqual(self.started, ["proof"])
        self._clean()

    def test_new_shared_inode_after_proof_refuses_on_rescan(self):
        run = self._run
        source = self.hidden / "extra"
        source.write_bytes(self.nonce)

        def link(*args):
            reply = run(*args)
            os.link(source, self.work / "frozen/new")
            return reply

        with patch.object(self, "_run", link), self.assertRaisesRegex(session.Refused, "shared links"):
            self._experiment("author")
        self.assertEqual(self.started, ["proof"])
        self._clean()

    def test_unavailable_launcher_and_expired_preparation(self):
        with patch.object(native, "program", side_effect=session.Refused("unavailable")):
            with self.assertRaisesRegex(session.Refused, "unavailable"):
                self._experiment("role")
        with native._layout() as layout, self.assertRaisesRegex(session.Refused, "deadline"):
            self._admit("controller", layout, time.monotonic() - 1)
        self.assertEqual(self.started, [])
        self._clean()

    def test_no_frozen_exception_below_a_writable_directory(self):
        with native._layout() as layout:
            paths, _ = self._admit("author", layout, time.monotonic() + 5)
            with self.assertRaisesRegex(session.Refused, "direct workspace children"):
                native._profile(paths, layout, frozen=(self.work / "frozen/data",))
        self._clean()

    def test_cleanup_does_not_follow_a_replacement_link(self):
        with self.assertRaises(KeyboardInterrupt), native._layout() as layout:
            layout["tmp"].rmdir()
            layout["tmp"].symlink_to(self.hidden)
            raise KeyboardInterrupt
        self._clean()

    def test_argument_budget_and_unadmitted_grants_refuse(self):
        with native._layout() as layout:
            paths, identities = self._admit("author", layout, time.monotonic() + 5)
            with patch.object(os, "sysconf", return_value=64), self.assertRaisesRegex(session.Refused, "budget"):
                native._prefix(paths, layout, identities)
            del identities[self.dep]
            with self.assertRaisesRegex(session.Refused, "not inspected"):
                native._prefix(paths, layout, identities)
        self._clean()

    def test_passing_native_proof_does_not_open_the_adapter_gate(self):
        self._experiment("author")
        settings = session.load(self.settings, "author")
        with patch.object(subprocess, "Popen") as start:
            with self.assertRaisesRegex(session.Refused, "incomplete"):
                session.prepare(settings, "author", self.work, {"claude": str(self.cli)})
            start.assert_not_called()
        self._clean()
