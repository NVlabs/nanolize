# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Native proof with disposable loopback fixtures and a fixed, locally built CLI double."""
import io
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
from contextlib import ExitStack, chdir, redirect_stdout
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from nanolize import execution_backends as processes
from nanolize import records
from nanolize.runners import _claude_seatbelt as native
from nanolize.runners import _claude_session as session
from nanolize.runners import _claude_stream as stream
from nanolize.runners import claude_author, claude_controller, claude_role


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

    def test_only_explicit_tcp_changes_the_offline_profile(self):
        offline, args = native._profile(self.paths, self.layout)
        online, direct = native._profile(self.paths, self.layout, outbound_tcp=True)
        self.assertEqual(args, direct)
        tcp = '(allow network-outbound (remote tcp "*:*"))\n'
        dns = '(allow network-outbound (literal "/private/var/run/mDNSResponder"))\n'
        self.assertNotIn("allow network", offline)
        self.assertNotIn("mDNSResponder", offline)
        self.assertEqual(online.count(tcp), 1)
        self.assertEqual(online.count(dns), 1)
        self.assertEqual(online.replace(tcp + dns, ""), offline)
        for flag in (1, "yes", None):
            with self.assertRaises(session.Refused):
                native._profile(self.paths, self.layout, outbound_tcp=flag)

    def test_only_the_seatbelt_controller_accepts_an_empty_tool_list(self):
        for adapter in session.BLOCKS:
            for backend in ("bwrap", "none", "seatbelt"):
                value = {"sandbox": backend, adapter: {"tools": ""}}
                if (backend, adapter) == ("seatbelt", "controller"):
                    self.assertEqual(session._settings(value, adapter)[adapter]["tools"], "")
                else:
                    with self.assertRaises(session.Refused):
                        session._settings(value, adapter)


@unittest.skipUnless(sys.platform == "darwin", "requires native macOS Seatbelt")
class NativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = Path(cls.enterClassContext(tempfile.TemporaryDirectory(dir="/private/tmp")))
        cls.tool = scratch / "probe"
        cls.verifier = scratch / "controller-verifier"
        subprocess.run(["/usr/bin/cc", "-std=c11", "-D_DARWIN_C_SOURCE", "-Wall", "-Werror",
                        str(Path(__file__).resolve().parents[1] / "scripts/claude_seatbelt_probe.c"),
                        "-o", str(cls.verifier)], check=True, timeout=60,
                       env={"HOME": str(scratch), "TMPDIR": str(scratch), "PATH": "/usr/bin:/bin"})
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

    def _admit(self, role, layout, deadline, *, covered=()):
        paths, identities = native._admit(self.settings, role, self.work, layout, deadline=deadline,
                                          covered=covered,
                                          handoff=self.handoff if role == "role" else None)
        if paths.cli_real != self.cli or self.cli.read_bytes() != self.tool.read_bytes():
            raise session.Refused("Only the synthetic canary may run")
        return paths, identities

    def _run(self, role, mode, layout, prefix, identities, deadline, *, cancel=False, env=None, ports=(), handoff=None):
        # Only a fixed test binary. No runner argv, host settings or input program.
        argv = [*prefix, str(self.cli), role, mode, str(handoff or self.handoff), str(self.alias), *ports]
        if env is None:
            env = native._environment(layout)
        else:
            self.assertIn(mode, ("delivery", "delivery-wait"))
            self.assertFalse(any(env["ANTHROPIC_API_KEY"] in item for item in argv))
        native._recheck(identities)
        native._budget(deadline)
        with subprocess.Popen(argv, cwd=self.work, env=env, start_new_session=True,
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
                    if mode in ("wait", "delivery-wait") and output.endswith(b"\n"):
                        if not output.startswith(b"ready "):
                            raise session.Refused("Detached probe did not start")
                        self.detached = processes.process_identity(int(output.split()[1]))
                        if not self.detached or self.detached["ppid"] != process.pid:
                            raise session.Refused("Untracked detached probe")
                        if cancel:
                            raise KeyboardInterrupt
                if process.wait(timeout=max(0, deadline - time.monotonic())):
                    raise session.Refused("Synthetic helper refused")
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

    def _experiment(self, role, *, wait=False, cancel=False, delivery=None):
        deadline = time.monotonic() + 15
        covered = (delivery["key_file"].parent,) if delivery is not None else ()
        with native._layout() as layout:
            secret = layout["proof"] / "secret"
            secret.write_bytes(self.nonce)
            paths, identities = self._admit(role, layout, deadline, covered=covered)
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
            repeated = self._admit(role, layout, deadline, covered=covered)
            if delivery is not None:
                with native._delivery(paths, layout, identities, reply=output, nonce=self.nonce, repeated=repeated,
                                      deadline=deadline, **delivery) as (checked, env):
                    self.delivered = env
                    mode = "delivery-wait" if wait else "delivery"
                    if wait:
                        deadline = min(deadline, time.monotonic() + 1)
                    data = self._run(role, mode, layout, prefix, checked, deadline, cancel=cancel, env=env)
                    return session._seatbelt_receipt([data], env["ANTHROPIC_API_KEY"])
            identities = native._verify_proof(output, self.nonce, paths, layout, identities, repeated)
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

    def _owner(self):
        path = self.root / "owner/key"
        path.parent.mkdir(mode=0o700)
        for source in (path, self.peer / "key"):
            source.write_text("synthetic-" + secrets.token_hex(16) + "\n")
            source.chmod(0o600)
        return {"authorized": True, "key_file": path}

    def _verify(self, paths, layout, prefix, identities, deadline, challenge, tcp):
        if paths.cli_real != self.cli or self.cli.read_bytes() != self.tool.read_bytes():
            raise session.Refused("Only the synthetic canary may run")
        role = "role" if paths.handoff else "author" if paths.writable else "controller"
        (layout["proof"] / "secret").write_bytes(self.nonce)
        with ExitStack() as stack:
            servers = []
            for family, addr in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
                server = stack.enter_context(socket.socket(family, socket.SOCK_DGRAM))
                server.bind((addr, 0))
                server.settimeout(2)
                server.set_inheritable(True)
                servers.append(server)
                with socket.socket(family, socket.SOCK_DGRAM) as control:
                    control.sendto(b"host", server.getsockname())
                    self.assertEqual(server.recv(16), b"host")
            ports = [*map(str, tcp), *(str(server.getsockname()[1]) for server in servers)]
            reply = self._run(role, "proof", layout, prefix, identities, deadline,
                              ports=[*ports, challenge.decode()], handoff=paths.handoff)
            self.assertFalse(select.select(servers, [], [], 0)[0])
            return reply

    def _approval(self, adapter, *, native_auth=False):
        settings = json.loads(self.settings.read_text())
        settings.update(model="fixture", author={"attempts": 1})
        self.settings.write_text(json.dumps(settings))
        return native._Approval(adapter=adapter, workspace=self.work.resolve(), settings_file=self.settings,
                                executable=self.cli, model="fixture", deadline=time.monotonic() + 15,
                                key_file=None if native_auth else self._owner()["key_file"],
                                max_budget_usd=0.05, verify=self._verify, frozen=(self.work / "frozen",),
                                native_auth=native_auth, authorize_key=not native_auth, outbound_tcp=not native_auth)

    def _call(self, approval, extra=""):
        adapter = approval.adapter
        result, schema = self.log / "answer.json", self.log / "schema.json"
        schema.write_text('{"type":"object","required":["answer"]}')
        settings = session.load(self.settings, adapter)
        output = io.StringIO()
        with (chdir(self.work), patch.object(sys, "stdin", io.StringIO("fixture-" + adapter + " " + extra)),
              patch.object(session, "end_with_session"), redirect_stdout(output)):
            if adapter == "author":
                code = claude_author._call(settings, approval=approval)
            else:
                runner = claude_controller if adapter == "controller" else claude_role
                code = runner._call(settings, result, schema, approval=approval)
        return code, [json.loads(line) for line in output.getvalue().splitlines()]

    def _direct(self, adapter):
        approval = self._approval(adapter)
        code, events = self._call(approval)
        self.assertEqual(code, 0)
        self.assertEqual(self.started, ["proof"])
        self.assertEqual([e["type"] for e in events if e["type"] == "nanolize.usage"], ["nanolize.usage"])
        if adapter != "author":
            self.assertEqual(json.loads((self.log / "answer.json").read_text()), {"answer": "ok"})
        if adapter == "role":
            self.assertEqual(events[0]["type"], "nanolize.tool")
        report = json.loads(next(self.log.glob("*/result.json")).read_text())
        self.assertEqual(report["usage"]["input_tokens"], 8)
        self.assertEqual(report["usage"]["output_tokens"], 3)
        self.assertEqual(report["cost_usd"], 0.01)
        for path in self.log.rglob("*"):
            if path.is_file():
                self.assertFalse(approval.key_file.read_bytes().strip() in path.read_bytes())
                self.assertNotIn(b"private output", path.read_bytes())
        with self.assertRaises(session.Refused):
            self._call(approval)
        self.assertEqual(self.started, ["proof"])
        self._clean()

    def test_direct_author(self):
        self._direct("author")

    def test_direct_controller(self):
        self._direct("controller")

    def _smoke(self, *, native_auth=False):
        grant = self._approval("controller", native_auth=native_auth)
        settings = json.loads(self.settings.read_text())
        settings.update(effort=None, controller={"tools": "", "timeout": 30})
        self.settings.write_text(json.dumps(settings))
        probe = native._ControllerProbe(binary=self.verifier, sha256=records.file_sha256(self.verifier),
                                        cli_sha256=records.file_sha256(self.tool), marker=self.nonce)
        return replace(grant, verify=probe)

    def test_native_controller_no_key_or_account_copy(self):
        grant = self._smoke(native_auth=True)
        with (patch.dict(os.environ, {"ANTHROPIC_API_KEY": "ambient", "CLAUDE_CODE_OAUTH_TOKEN": "ambient",
                                      "ANTHROPIC_AUTH_TOKEN": "ambient", "CLAUDE_CONFIG_DIR": str(self.hidden)}),
              patch("nanolize.runners._claude_login._seatbelt_api_key") as reader,
              patch("nanolize.runners._claude_login.read") as legacy,
              patch.object(stream, "run", wraps=stream.run) as run):
            code, events = self._call(grant)
            reader.assert_not_called()
            legacy.assert_not_called()
        self.assertEqual(code, 0)
        self.assertEqual(events[0]["usage"]["input_tokens"], 6)
        self.assertEqual(json.loads((self.log / "answer.json").read_text()), {"answer": "ok"})
        self.assertFalse((self.root / "owner").exists())
        self.assertEqual(run.call_count, 1)
        self.assertNotIn("--bare", run.call_args.args[0])
        self.assertEqual(run.call_args.args[4], {})
        for path in self.log.rglob("*"):
            if path.is_file():
                for text in (b"private diagnostic", b"Claude Max", b"ambient", b"control_response",
                             b"private@example.invalid", b"Fixture Org", b"storedClaudeAiLogin"):
                    self.assertNotIn(text, path.read_bytes())
        with self.assertRaises(session.Refused):
            self._call(grant)
        self._clean()

    def test_native_controller_refuses_mixed_authority_and_network(self):
        grant = self._smoke(native_auth=True)
        with patch.object(subprocess, "Popen") as start:
            for wrong in ({"authorize_key": True}, {"outbound_tcp": True}, {"key_file": self.settings},
                          {"native_auth": 1}, {"native_auth": False}, {"verify": self._verify}):
                with self.subTest(wrong=wrong), self.assertRaises(session.Refused):
                    self._call(replace(grant, **wrong))
            with self.assertRaises(session.Refused):
                session._settings({"sandbox": "seatbelt", "native_auth": True}, "controller")
            start.assert_not_called()
        with (patch.object(native, "_challenge", return_value=b""),
              patch.object(stream, "run") as launch, self.assertRaisesRegex(session.Refused, "Incomplete")):
            self._call(grant)
        launch.assert_not_called()
        self._clean()

    def test_native_mixed_status_stops_before_headless_start(self):
        (self.work / "frozen/mixed").touch()
        grant = self._smoke(native_auth=True)
        with (patch.object(stream, "run") as launch,
              patch.object(stream, "_native_plan", wraps=stream._native_plan) as status,
              self.assertRaisesRegex(session.Refused, "ambiguous") as refusal):
            self._call(grant)
        self.assertIsNone(refusal.exception.__context__)
        status.assert_called_once()
        self.assertEqual(status.call_args.args[3], {})
        launch.assert_not_called()
        self.assertFalse((self.log / "answer.json").exists())
        for path in self.log.rglob("*"):
            if path.is_file():
                for text in (b"private diagnostic", b"private@example.invalid", b"Fixture Org", b"managed key"):
                    self.assertNotIn(text, path.read_bytes())
        self._clean()

    def test_native_status_deadline_and_cancellation_reap_without_prompt(self):
        (self.work / "frozen/status-wait").touch()
        exchange = stream._exchange

        def interrupt(child, data, deadline, *, limit):
            self.child = child
            self.assertEqual(data, b"")
            self.assertLessEqual(deadline, time.monotonic() + 3)
            if cancel:
                raise KeyboardInterrupt
            yield from exchange(child, data, min(deadline, time.monotonic() + 0.5), limit=limit)

        for cancel in (True, False):
            with (self.subTest(cancel=cancel), patch.object(stream, "_exchange", interrupt),
                  patch.object(stream, "run") as launch,
                  self.assertRaises(KeyboardInterrupt if cancel else session.Refused)):
                self._call(self._smoke(native_auth=True))
            self.assertIsNotNone(self.child.returncode)
            launch.assert_not_called()
            self.assertFalse((self.log / "answer.json").exists())
            self._clean()

    def test_native_status_requires_fresh_admission_before_headless(self):
        status = stream._native_plan

        def changed(*args):
            plan = status(*args)
            (self.work / "frozen/late").symlink_to(self.hidden / "credential")
            return plan

        with (patch.object(stream, "_native_plan", changed), patch.object(stream, "run") as launch,
              self.assertRaisesRegex(session.Refused, "link leaves")):
            self._call(self._smoke(native_auth=True))
        launch.assert_not_called()
        self._clean()

    def test_native_controller_stops_and_cleans_session(self):
        exchange = stream._exchange

        def stop(child, data, deadline, plan=None, **options):
            if plan is None:
                yield from exchange(child, data, deadline, **options)
                return
            self.assertEqual(plan, "Claude Max")
            self.child = child
            for event in exchange(child, data, min(deadline, time.monotonic() + 1), plan):
                yield event
                if cancel:
                    raise KeyboardInterrupt

        for cancel in (True, False):
            with (self.subTest(cancel=cancel), patch.object(stream, "_exchange", stop),
                  patch.object(stream, "run", wraps=stream.run) as run):
                grant = self._smoke(native_auth=True)
                if cancel:
                    with self.assertRaises(KeyboardInterrupt):
                        self._call(grant, "fixture-wait")
                else:
                    self.assertEqual(self._call(grant, "fixture-wait")[0], 124)
                self.assertIsNotNone(self.child.returncode)
                self.assertEqual(run.call_args.args[4], {})
                self.assertFalse((self.log / "answer.json").exists())
                self._clean()

    def _offline_controller(self, probe):
        deadline = time.monotonic() + 15
        nonce = secrets.token_hex(16).encode()
        with native._layout() as layout:
            paths, identities = self._admit("controller", layout, deadline)
            prefix = native._prefix(paths, layout, identities, frozen=(self.work / "frozen",))
            args = paths, layout, prefix, identities, deadline, nonce
            with self.assertRaisesRegex(session.Refused, "trusted verifier"):
                native._challenge(self._verify, *args, offline=True)
            with self.assertRaisesRegex(session.Refused, "policy differ"):
                native._challenge(probe, *args)
            reply = native._challenge(probe, *args, offline=True)
            proof = reply, nonce, paths, layout, identities, self._admit("controller", layout, deadline)
            native._verify_proof(*proof)
            with self.assertRaisesRegex(session.Refused, "Incomplete"):
                native._verify_proof(*proof, outbound_tcp=True)
        self._clean()

    def test_controller_independent_verifier_and_tool_free_cli(self):
        grant = self._smoke()
        with patch("nanolize.runners._claude_login._seatbelt_api_key") as reader:
            self._offline_controller(grant.verify)
            reader.assert_not_called()
        with patch.object(stream, "run", wraps=stream.run) as run:
            code, events = self._call(grant)
        self.assertEqual(code, 0)
        self.assertEqual([e["type"] for e in events], ["nanolize.usage"])
        self.assertEqual(run.call_count, 1)
        argv = run.call_args.args[0]
        self.assertEqual(argv[argv.index("--tools") + 1], "")
        self.assertNotIn("--dangerously-skip-permissions", argv)
        self.assertNotIn(str(self.verifier), argv)
        self.assertEqual(run.call_args.args[4], {})
        self.assertEqual(json.loads((self.log / "answer.json").read_text()), {"answer": "ok"})
        self._clean()

    def test_controller_requires_pinned_verifier_cli_and_fixture(self):
        grant = self._smoke()
        with patch("nanolize.runners._claude_login._seatbelt_api_key") as reader:
            for wrong in ({"cli_sha256": "0" * 64}, {"sha256": "0" * 64},
                          {"binary": self.cli}, {"marker": b"0" * 32}):
                with self.subTest(wrong=wrong), self.assertRaises(session.Refused):
                    self._call(replace(grant, verify=replace(grant.verify, **wrong)))
            with self.assertRaises(session.Refused):
                self._call(replace(grant, verify=self._verify))
            reader.assert_not_called()
        self._clean()

    def test_controller_rejects_prefix_and_policy_changes_before_key(self):
        grant = self._smoke()
        challenge = native._challenge
        with native._layout() as layout:
            deadline = time.monotonic() + 15
            paths, identities = self._admit("controller", layout, deadline)
            prefix = native._prefix(paths, layout, identities, frozen=(self.work / "frozen",), outbound_tcp=True)
            with self.assertRaisesRegex(session.Refused, "policy differ"):
                challenge(grant.verify, paths, layout, prefix, identities, deadline,
                          secrets.token_hex(16).encode(), offline=True)

        def mismatch(verify, paths, layout, prefix, *args, **kwargs):
            return challenge(verify, paths, layout, prefix + ["-D", "WORK=/"], *args, **kwargs)

        with (patch.object(native, "_challenge", mismatch),
              patch("nanolize.runners._claude_login._seatbelt_api_key") as reader,
              self.assertRaisesRegex(session.Refused, "policy differ")):
            self._call(grant)
        reader.assert_not_called()
        self._clean()

    def test_controller_rechecks_visible_file_after_verifier(self):
        grant = self._smoke()
        challenge = native._challenge

        def mutate(*args, **kwargs):
            reply = challenge(*args, **kwargs)
            (self.work / "visible").write_bytes(b"x" * 32)
            return reply

        with (patch.object(native, "_challenge", mutate),
              patch("nanolize.runners._claude_login._seatbelt_api_key") as reader,
              self.assertRaisesRegex(session.Refused, "changed after inspection")):
            self._call(grant)
        reader.assert_not_called()
        self.assertEqual(list(self.anchor.iterdir()), [self.handoff])

    def test_controller_verifier_interruption_reaps_before_credential_access(self):
        grant = self._smoke()
        communicate = subprocess.Popen.communicate

        def cancel(proc, *args, **kwargs):
            if proc.args[0] == self.verifier:
                self.child = proc
                raise KeyboardInterrupt
            return communicate(proc, *args, **kwargs)

        with (patch.object(subprocess.Popen, "communicate", cancel),
              patch("nanolize.runners._claude_login._seatbelt_api_key") as reader,
              self.assertRaises(KeyboardInterrupt)):
            self._call(grant)
        reader.assert_not_called()
        self.assertIsNotNone(self.child.returncode)
        self._clean()

    def test_controller_tool_evidence_refuses_and_discards_answer(self):
        with self.assertRaisesRegex(session.Refused, "output validation"):
            self._call(self._smoke(), "unexpected-tool")
        self.assertFalse((self.log / "answer.json").exists())
        self.assertFalse(list(self.log.glob("*/events.jsonl")))
        self._clean()

    def test_callback_cannot_deliver_non_fixture_key(self):
        grant = self._approval("controller")
        grant.key_file.write_text("invalid-fixture")
        with patch.object(stream, "run") as launch, self.assertRaisesRegex(session.Refused, "synthetic marker"):
            self._call(grant)
        launch.assert_not_called()
        self._clean()

    def test_direct_structured_role(self):
        self._direct("role")

    def test_direct_requires_complete_host_approval_before_read(self):
        approval = self._approval("controller")
        with patch("nanolize.runners._claude_login._seatbelt_api_key") as reader:
            for wrong in ({"outbound_tcp": False}, {"outbound_tcp": 1}, {"authorize_key": "yes"},
                          {"verify": None}, {"deadline": float("inf")}, {"deadline": 0}, {"model": "other"},
                          {"max_budget_usd": 0}, {"workspace": self.peer}, {"executable": self.tool}):
                with self.subTest(wrong=wrong), self.assertRaises(session.Refused):
                    self._call(replace(approval, **wrong))
            with chdir(self.work), self.assertRaises(session.Refused):
                session.programs(session.load(self.settings), adapter="author", approval=approval)
            with self.assertRaises(session.Refused):
                session._settings({"sandbox": "seatbelt", "outbound_tcp": True}, "controller")
            reader.assert_not_called()
        self.assertFalse(self.started)
        self._clean()

    def test_direct_incomplete_or_unobserved_proof_cannot_release_key(self):
        approval = self._approval("author")
        with patch("nanolize.runners._claude_login._seatbelt_api_key") as reader:
            for verify, message in ((lambda *args: b"", "loopback"),
                                    (lambda *args: self._verify(*args)[:-1], "Incomplete")):
                attempt = replace(approval, verify=verify)
                with self.assertRaisesRegex(session.Refused, message):
                    self._call(attempt)
                with self.assertRaises(session.Refused):
                    self._call(attempt)
            reader.assert_not_called()
        self.assertEqual(self.started, ["proof"])
        self._clean()

    def test_direct_never_starts_with_empty_prefix_or_route_override(self):
        approval = self._approval("controller")
        with (patch("nanolize.runners._claude_login._seatbelt_api_key") as reader,
              patch.object(stream, "run") as launch):
            with patch.object(native, "_prefix", return_value=[]), self.assertRaisesRegex(session.Refused, "prefix"):
                self._call(approval)
            with patch.dict(os.environ, {"HTTPS_PROXY": "unsupported"}), self.assertRaisesRegex(session.Refused, "override"):
                self._call(replace(approval))
            reader.assert_not_called()
            launch.assert_not_called()
        self._clean()

    def test_direct_startup_failure_consumes_approval_and_clears_environment(self):
        approval = self._approval("role")
        start = subprocess.Popen

        def fail_cli(argv, **kwargs):
            if "ANTHROPIC_API_KEY" in kwargs.get("env", {}):
                self.delivered = kwargs["env"]
                raise OSError("fixture")
            return start(argv, **kwargs)

        with patch.object(subprocess, "Popen", fail_cli), self.assertRaisesRegex(session.Refused, "startup"):
            self._call(approval)
        self.assertEqual(self.delivered, {})
        with self.assertRaises(session.Refused):
            self._call(approval)
        self.assertEqual(self.started, ["proof"])
        self._clean()

    def test_direct_hard_link_after_proof_blocks_key(self):
        def change(*args):
            reply = self._verify(*args)
            os.link(self.hidden / "tests", self.dep / "later")
            return reply

        approval = replace(self._approval("role"), verify=change)
        with (patch("nanolize.runners._claude_login._seatbelt_api_key") as reader,
              self.assertRaisesRegex(session.Refused, "shared links")):
            self._call(approval)
        reader.assert_not_called()
        self._clean()

    def test_direct_leak_in_stream_or_handoff_refuses_without_publication(self):
        approval = self._approval("role")
        for extra in ("fixture-leak", "bad-answer"):
            with self.subTest(extra=extra), self.assertRaisesRegex(session.Refused, "output validation") as error:
                self._call(replace(approval), extra)
            self.assertIsNone(error.exception.__context__)
            self.assertFalse((self.log / "answer.json").exists())
            self.assertFalse(list(self.log.glob("*/events.jsonl")))
            self._clean()

    def test_direct_timeout_keeps_only_partial_usage(self):
        approval = self._approval("author")
        run = stream.run

        def short(argv, workspace, text, log, env, deadline, *args):
            self.delivered = env
            return run(argv, workspace, text, log, env, min(deadline, time.monotonic() + 1.5), *args)

        with patch.object(stream, "run", short):
            code, events = self._call(approval, "fixture-wait")
        self.assertEqual(code, 124)
        self.assertEqual(self.delivered, {})
        self.assertTrue(events[0]["partial"])
        self.assertEqual(events[0]["usage"]["input_tokens"], 4)
        self.assertNotIn("nanolize.usage", [event["type"] for event in events])
        self._clean()

    def test_direct_cancel_during_stream_clears_environment_and_reaps_child(self):
        approval = self._approval("controller")
        exchange = stream._exchange

        def cancel(proc, *args):
            self.child = proc
            for line in exchange(proc, *args):
                yield line
                raise KeyboardInterrupt

        with (patch.object(stream, "_exchange", cancel),
              patch.object(stream, "run", wraps=stream.run) as run, self.assertRaises(KeyboardInterrupt)):
            self._call(approval, "fixture-wait")
        self.assertEqual(run.call_args.args[4], {})
        self.assertIsNotNone(self.child.returncode)
        self.assertFalse(list(self.log.glob("*/events.jsonl")))
        self._clean()

    def test_offline_delivery_after_proof_and_no_reuse(self):
        owner = self._owner()
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "foreign", "ANTHROPIC_AUTH_TOKEN": "foreign",
                                     "CLAUDE_CODE_OAUTH_TOKEN": "other"}):
            counts = self._experiment("role", delivery=owner)
        self.assertEqual(counts, {"input_tokens": 2, "output_tokens": 1, "cached_input_tokens": 0})
        self.assertEqual(self.delivered, {})
        self.assertEqual(self.started, ["proof", "delivery"])
        self._experiment("author")
        self.assertEqual(self.started[-2:], ["proof", "session"])
        self._clean()

    def test_other_session_credential_is_neither_read_nor_delivered(self):
        owner = self._owner()
        peer = self.peer / "key"
        before = peer.read_bytes()
        with patch("nanolize.runners._claude_login._seatbelt_api_key") as reader:
            with self.assertRaisesRegex(session.Refused, "overlaps session storage"):
                self._experiment("author", delivery={**owner, "key_file": peer})
            reader.assert_not_called()
        self._experiment("author", delivery=owner)
        self.assertTrue(peer.read_bytes() == before)
        self._clean()

    def test_delivery_cleanup_after_deadline_or_cancellation(self):
        owner = self._owner()
        for cancel, error in ((False, TimeoutError), (True, KeyboardInterrupt)):
            self.detached = None
            with self.subTest(cancel=cancel), self.assertRaises(error):
                self._experiment("author", wait=True, cancel=cancel, delivery=owner)
            self.assertEqual(self.delivered, {})
            self.assertIsNotNone(self.detached)
            self.assertFalse(processes.process_matches(self.detached))
            self._clean()

    def test_only_synthetic_markers_and_no_output_on_failure(self):
        owner = self._owner()
        path = owner["key_file"]
        marker = path.read_bytes().strip()
        path.write_bytes(b"invalid-fixture")
        with self.assertRaisesRegex(session.Refused, "synthetic marker"):
            self._experiment("controller", delivery=owner)
        self.assertEqual(self.started, ["proof"])
        self._clean()
        path.write_bytes(marker)
        run = self._run

        def contaminated(*args, **kwargs):
            result = run(*args, **kwargs)
            return marker + result if "env" in kwargs else result

        with patch.object(self, "_run", side_effect=contaminated), self.assertRaises(session.Refused) as error:
            self._experiment("controller", delivery=owner)
        self.assertEqual(self.started[-2:], ["proof", "delivery"])
        self.assertNotIn(marker.decode(), str(error.exception))
        self.assertEqual(self.delivered, {})
        self.assertEqual(path.read_bytes(), marker)
        self._clean()

    def test_authorization_proof_and_network_fail_before_read(self):
        owner = self._owner()
        with patch("nanolize.runners._claude_login._seatbelt_api_key") as reader:
            for override in ({"authorized": False}, {"network": "direct"}, {"key_file": self.work / "visible"}):
                with self.subTest(override=override), self.assertRaises(session.Refused):
                    self._experiment("controller", delivery={**owner, **override})
            with patch.dict(os.environ, {"https_proxy": "private-url"}), self.assertRaises(session.Refused) as error:
                self._experiment("controller", delivery=owner)
            self.assertNotIn("private-url", str(error.exception))
            with patch.object(self, "_run", return_value=b"bad proof"), self.assertRaises(session.Refused):
                self._experiment("author", delivery=owner)
            reader.assert_not_called()
        self.assertNotIn("delivery", self.started)
        self._clean()

    def test_no_ipv4_or_ipv6_loopback_connection(self):
        listeners = []
        for family, addr in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
            server = self.enterContext(socket.socket(family, socket.SOCK_STREAM))
            server.bind((addr, 0))
            server.listen(1)
            server.settimeout(2)
            with socket.socket(family, socket.SOCK_STREAM) as control:
                control.settimeout(2)
                control.connect(server.getsockname())
                server.accept()[0].close()
            listeners.append(server)
        deadline = time.monotonic() + 10
        with native._layout() as layout:
            paths, ids = self._admit("author", layout, deadline)
            prefix = native._prefix(paths, layout, ids, frozen=(self.work / "frozen",))
            ports = [str(s.getsockname()[1]) for s in listeners]
            self.assertEqual(self._run("author", "network", layout, prefix, ids, deadline, ports=ports),
                             b"loopback denied\n")
        self.assertFalse(select.select(listeners, [], [], 0)[0])
        self._clean()
