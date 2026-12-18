# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Offline qualification. Every credential here is a disposable synthetic marker."""
import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from nanolize import effort_runner, execution
from nanolize.runners import _claude_login as login
from nanolize.runners import _claude_seatbelt as native
from nanolize.runners import _claude_session as session
from nanolize.runners import _claude_stream as stream


def marker():
    return "synthetic-" + secrets.token_hex(16)


@unittest.skipUnless(os.name == "posix", "requires descriptor-relative Unix file operations")
class SourceTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory(dir="/private/tmp" if sys.platform == "darwin"
                                                                 else "/tmp"))).resolve()
        self.path = root / "owner/key"
        self.path.parent.mkdir(mode=0o700)
        self.key = marker()
        self.path.write_text(self.key + "\n")
        self.path.chmod(0o600)
        # Exercise the POSIX checks separately on Linux. Only macOS can qualify actual ACLs.
        if sys.platform != "darwin":
            self.enterContext(patch.object(login, "_no_acl", return_value=True))

    def refused(self, path):
        with self.assertRaisesRegex(session.Refused, "private, readable owner") as error:
            login._seatbelt_api_key(path)
        self.assertNotIn(self.key, str(error.exception))
        self.assertNotIn(str(path), str(error.exception))

    def test_only_one_private_regular_file(self):
        self.assertEqual(login._seatbelt_api_key(self.path), self.key)
        self.path.chmod(0o400)
        self.assertEqual(login._seatbelt_api_key(self.path), self.key)
        for mode in (0o000, 0o500, 0o640, 0o604):
            self.path.chmod(mode)
            self.refused(self.path)
        self.path.chmod(0o600)
        self.path.parent.chmod(0o750)
        self.refused(self.path)
        self.path.parent.chmod(0o700)
        with patch.object(os, "getuid", return_value=os.getuid() + 1):
            self.refused(self.path)
        with patch.object(login, "_no_acl", side_effect=OSError(self.key)):
            self.refused(self.path)

    @unittest.skipUnless(sys.platform == "darwin", "requires a Darwin extended ACL")
    def test_extra_acl_on_an_otherwise_private_file(self):
        subprocess.run(["/bin/chmod", "+a", "everyone allow read", str(self.path)], check=True, env={})
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.refused(self.path)

    def test_no_alias_fifo_directory_or_missing_source(self):
        link = self.path.with_name("alias")
        link.symlink_to(self.path)
        self.refused(link)
        parent = self.path.parent
        alias = parent.with_name("redirect")
        alias.symlink_to(parent)
        self.refused(alias / "key")
        self.refused(parent / ".." / parent.name / "key")
        self.refused(Path("relative/owner/key"))
        self.refused(parent / "missing")
        fifo = parent / "fifo"
        os.mkfifo(fifo, 0o600)
        self.refused(fifo)
        self.refused(parent)
        os.link(self.path, parent / "extra")
        self.refused(self.path)

    def test_bounded_single_line_and_no_file_replacement(self):
        for invalid in (b"", b"\n", b"\x00", b"\xff", b"two\nlines", b"a\n\n", b"a b", b"x" * 4097):
            self.path.write_bytes(invalid)
            self.refused(self.path)
        self.path.write_text(self.key)
        read = os.read

        def replace(fd, length):
            value = read(fd, length)
            other = self.path.with_name("other")
            other.write_text(self.key)
            other.chmod(0o600)
            other.replace(self.path)
            return value

        with patch.object(os, "read", side_effect=replace):
            self.refused(self.path)


class CredentialTests(unittest.TestCase):
    def test_no_adapter_login_or_key_read_on_production_path(self):
        with (patch.object(native, "program", return_value="/usr/bin/sandbox-exec"),
              patch.object(login, "_seatbelt_api_key") as read, patch.object(login, "read") as legacy,
              self.assertRaisesRegex(session.Refused, "incomplete")):
            session.programs({"sandbox": "seatbelt"})
        read.assert_not_called()
        legacy.assert_not_called()

    def test_authority_deadline_and_overrides_checked_before_proof_or_read(self):
        def attempt(**changes):
            params = dict(authorized=True, key_file=Path("/never-read"), deadline=float("inf"))
            with native._delivery(None, None, {}, reply=b"", nonce=b"", repeated=None, **(params | changes)):
                self.fail("Unexpected handoff")

        with (patch.dict(os.environ, {}, clear=True), patch.object(native, "_verify_proof") as proof,
              patch.object(login, "_seatbelt_api_key") as read):
            for flag in (None, 1, "yes", False):
                with self.assertRaisesRegex(session.Refused, "explicit owner"):
                    attempt(authorized=flag)
            with self.assertRaisesRegex(session.Refused, "deadline"):
                attempt(deadline=0)
            for network in ("direct", "proxy", "", None):
                with self.assertRaisesRegex(session.Refused, "offline"):
                    attempt(network=network)
            for name in ("HTTPS_PROXY", "http_proxy", "ALL_PROXY", "no_proxy", "ANTHROPIC_BASE_URL",
                         "ANTHROPIC_CUSTOM_HEADERS", "NODE_EXTRA_CA_CERTS", "NODE_TLS_REJECT_UNAUTHORIZED",
                         "SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE"):
                secret = marker()
                with patch.dict(os.environ, {name: secret}), self.assertRaisesRegex(session.Refused, "override") as e:
                    attempt()
                self.assertNotIn(secret, str(e.exception))
            proof.assert_not_called()
            read.assert_not_called()

    def test_no_credential_in_worker_environment_request_logs_or_records(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        workspace = root / "work"
        workspace.mkdir()
        run = root / "run"
        probe = root / "probe.py"
        probe.write_text("""import json, os, pathlib, sys
assert not set(os.environ).intersection(('ANTHROPIC_API_KEY','ANTHROPIC_AUTH_TOKEN','CLAUDE_CODE_OAUTH_TOKEN'))
pathlib.Path(sys.argv[1]).write_text(json.dumps({'answer': 'ok'}))
print(json.dumps({'type':'turn.completed','usage':{'input_tokens':2,'output_tokens':1}}))
""")
        config = {"runner_argv": [sys.executable, "-I", "-S", "-B", str(probe), "{result_path}"],
                  "synthetic": True, "model": "fixture", "run_timeout": 10}
        schema = {"type": "object", "required": ["answer"], "additionalProperties": False,
                  "properties": {"answer": {"type": "string"}}}
        key = marker()
        with patch.dict(os.environ, dict.fromkeys(login.GIVEN, key)):
            for env in (execution._worker_environment(scheduler=False), effort_runner._environment()):
                self.assertTrue(set(login.GIVEN).isdisjoint(env))
            result = effort_runner.run_agent("solver", workspace, "synthetic", schema, run, config=config, private=[])
        self.assertEqual(result["status"], "completed")
        self.assertNotIn(key, json.dumps(config))
        self.assertLessEqual({"request.json", "run.json", "stdout.ndjson", "stderr.log"}, {p.name for p in run.iterdir()})
        for path in run.rglob("*"):
            if path.is_file():
                self.assertFalse(key.encode() in path.read_bytes(), path.name)


class StreamTests(unittest.TestCase):
    def setUp(self):
        self.key = marker()
        self.init = b'{"type":"system","subtype":"init","model":"fixture"}'
        self.result = {"type": "result", "is_error": False, "subtype": "success", "result": "{}",
                       "num_turns": 1, "usage": {"input_tokens": 3, "output_tokens": 2}}
        self.success = json.dumps(self.result).encode()

    def _frame(self, account, **changes):
        response = {"subtype": "success", "request_id": "nanolize-init", "response": {"account": account}}
        return json.dumps({"type": "control_response", "response": response | changes}).encode()

    def test_native_initialization_requires_a_matching_first_party_subscription(self):
        frame = self._frame
        first = {"apiProvider": "firstParty"}
        for tier in ("Claude Max", "Claude Pro"):
            self.assertTrue(stream._subscription(frame(first | {"subscriptionType": tier}), tier))
        max_plan = first | {"subscriptionType": "Claude Max"}
        for line in (frame({}), frame(first | {"tokenSource": "none"}),
                     frame(max_plan | {"apiKeySource": "ANTHROPIC_API_KEY"}),
                     frame(max_plan | {"apiProvider": "other"}), frame(max_plan, request_id="other"),
                     frame(max_plan, subtype="error"), frame(max_plan, error="denied"), b"no JSON"):
            with self.assertRaises(ValueError):
                stream._subscription(line, "Claude Max")

    def test_native_optional_identity_fields_are_bounded_and_discarded(self):
        account = {"apiProvider": "firstParty", "subscriptionType": "Claude Pro"}
        email, org = {"email": "example+test@example.invalid"}, {"organization": "Société A"}
        for extra in (email, org, email | org):
            line = self._frame(account | extra)
            self.assertIs(stream._subscription(line, "Claude Pro"), True)
            with self.assertRaises(ValueError):
                stream._subscription(line, "Claude Max")
        for field in ("email", "organization"):
            for value in (None, False, {}, [], "", " ", "a\nb", "a\x00b", "x" * 257, " x", "x "):
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    stream._subscription(self._frame(account | {field: value}), "Claude Pro")
        for extra in ({"email": "name"}, {"email": "a@@b"}, {"email": "a b@x"}, {"orgId": "id"},
                      {"tokenSource": "none"}, {"apiKeySource": "none"}, {"subscriptionType": "Console"}):
            with self.assertRaises(ValueError):
                stream._subscription(self._frame(account | email | org | extra), "Claude Pro")
        duplicate = self._frame(account | email).replace(b'"email":', b'"email":"x@y","email":')
        with self.assertRaises(ValueError):
            stream._subscription(duplicate, "Claude Pro")

    def test_native_status_rejects_console_mixed_and_unknown_routes(self):
        status = {"loggedIn": True, "authMethod": "claude.ai", "storedClaudeAiLogin": True,
                  "apiProvider": "firstParty", "subscriptionType": "max", "email": None, "orgName": None}

        def plan(**changes):
            return stream._status(json.dumps(status | changes).encode())

        self.assertEqual(plan(), "Claude Max")
        for tier in ("max_other", "max_5x", "max_20x"):
            self.assertEqual(plan(planTier=tier), "Claude Max")
        self.assertEqual(plan(subscriptionType="pro", planTier="pro", email="a@example.invalid", orgName="Test"),
                         "Claude Pro")
        for key in ("loggedIn", "authMethod", "storedClaudeAiLogin", "apiProvider", "subscriptionType"):
            with self.assertRaises(ValueError):
                stream._status(json.dumps({k: v for k, v in status.items() if k != key}).encode())
        for changes in ({"authMethod": "api_key", "apiKeySource": "/login managed key"},
                        {"apiKeySource": "/login managed key"}, {"apiKeySource": None}, {"authMethod": "none"},
                        {"tokenSource": "oauth"}, {"apiProvider": "bedrock"}, {"storedClaudeAiLogin": 1},
                        {"loggedIn": 1}, {"subscriptionType": "team"}, {"subscriptionType": []},
                        {"planTier": "pro"}, {"planTier": "unknown"}, {"subscriptionType": "pro", "planTier": "max_5x"},
                        {"email": {}}, {"orgName": "\n"}, {"futureRoute": "unknown"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                plan(**changes)

    @unittest.skipUnless(os.name == "posix", "Seatbelt transport requires selectable pipes")
    def test_native_missing_login_withholds_prompt(self):
        script = """import json, sys
first = json.loads(sys.stdin.readline())
assert first['type'] == 'control_request' and first['request']['subtype'] == 'initialize'
print(json.dumps({'type': 'control_response', 'response': {'request_id': first['request_id'],
    'subtype': 'success', 'response': {'account': {'apiProvider':'firstParty','tokenSource':'none'}}}}), flush=True)
print(len(sys.stdin.read()))
"""
        with subprocess.Popen([sys.executable, "-I", "-S", "-B", "-c", script], env={},
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
            try:
                with self.assertRaises(ValueError):
                    list(stream._exchange(child, b"must stay private", time.monotonic() + 5, "Claude Max"))
            finally:
                child.stdin.close()
                child.wait(timeout=5)
            self.assertEqual(child.stdout.read(), b"0\n")
            self.assertEqual(child.returncode, 0)

    def test_native_smoke_retains_only_fixed_answer_and_accounting(self):
        init = dict(json.loads(self.init), tools=[], apiKeySource="none")
        assistant = {"type": "assistant", "message": {"id": self.key, "usage": {"input_tokens": 3},
                     "content": [{"type": "text", "text": self.key}]}}
        result = self.result | {"total_cost_usd": 0.02, "result": '{"answer":"ok"}'}

        def receive(*events, role="controller", tool_free=True):
            lines = (json.dumps(event).encode() for event in events)
            return stream._receive(lines, None, role, "fixture", None, tool_free=tool_free)

        code, _, events = receive(init, assistant, result)
        self.assertEqual(code, 0)
        self.assertNotIn(self.key, events)
        final = json.loads(events.splitlines()[-1])
        self.assertEqual(json.loads(final["result"]), {"answer": "ok"})
        self.assertEqual(final["usage"]["output_tokens"], 2)
        self.assertEqual(final["total_cost_usd"], 0.02)
        for changes in ({"apiKeySource": "apiKeyHelper"}, {"apiKeySource": None}, {"tools": ["Read"]}):
            with self.assertRaises(ValueError):
                receive(init | changes, result)
        for answer in ({"answer": self.key}, {"answer": "ok", "extra": self.key}):
            with self.assertRaises(ValueError):
                receive(init, result | {"result": json.dumps(answer)})
        with self.assertRaises(ValueError):
            receive(init, result, role="author")
        with self.assertRaises(ValueError):
            receive(init, result, tool_free=False)

    def test_projection_preserves_command_evidence_and_counts_final_usage_once(self):
        assistant = {"type": "assistant", "message": {"id": "one", "usage": {"input_tokens": 5},
                     "content": [{"type": "text", "text": "private"},
                                 {"type": "tool_use", "name": "Bash", "id": "cmd",
                                  "input": {"command": "echo synthetic", "description": "private"}}]}}
        user = {"type": "user", "message": {"content": [
            {"type": "tool_result", "tool_use_id": "cmd", "is_error": True,
             "content": "Exit code 7\nprivate"}]}}
        result = self.result | {"modelUsage": {"fixture": {"inputTokens": 11, "cacheReadInputTokens": 6,
                                                          "cacheCreationInputTokens": 4, "outputTokens": 9}}}
        lines = [self.init, *(json.dumps(e).encode() for e in (assistant, user, result))]
        code, answer, events = stream._receive(lines, self.key, "author", "fixture", None)
        self.assertEqual(code, 0)
        self.assertIsNone(answer)
        self.assertNotIn("private", events)
        log = Path(self.enterContext(tempfile.TemporaryDirectory())) / "events.jsonl"
        session.write(log, events)
        found = session.read(log)
        self.assertEqual(found["counts"], {"input": 11, "cache_read": 6, "cache_creation": 4, "output": 9})
        self.assertEqual(found["commands"][0]["exit_code"], 7)
        self.assertEqual(found["commands"][0]["command"], "echo synthetic")

    def test_bad_or_incomplete_stream_and_wrong_model_refuse(self):
        for lines in ([self.init], [self.success], [self.init, self.init, self.success],
                      [self.init, self.success, self.success], [self.init, b'\xff'],
                      [self.init, b'{"type":"result","type":"assistant"}'],
                      [self.init.replace(b"fixture", b"other"), self.success]):
            with self.assertRaises(ValueError):
                stream._receive(lines, self.key, "controller", "fixture", None)
        for fields in ({"num_turns": 2}, {"total_cost_usd": -1}, {"is_error": True},
                       {"usage": {"input_tokens": 2, "output_tokens": True}}):
            with self.assertRaises(ValueError):
                stream._receive([self.init, json.dumps(self.result | fields).encode()],
                                self.key, "author", "fixture", None)

    def test_escaped_credential_in_controller_json_refuses(self):
        answer = json.dumps({"answer": self.key}).replace("synthetic", r"\u0073ynthetic")
        terminal = json.dumps(self.result | {"result": answer}).encode()
        with self.assertRaises(ValueError):
            stream._receive([self.init, terminal], self.key, "controller", "fixture", None)

    def test_failed_call_preserves_measured_usage_without_error_text_or_answer(self):
        failure = self.result | {"is_error": True, "subtype": "error_max_turns", "result": "personal text"}
        code, answer, events = stream._receive([self.init, json.dumps(failure).encode()],
                                               self.key, "role", "fixture", None)
        self.assertEqual(code, 1)
        self.assertIsNone(answer)
        self.assertNotIn("personal text", events)
        terminal = json.loads(events.splitlines()[-1])
        self.assertTrue(terminal["is_error"])
        self.assertEqual(terminal["usage"]["input_tokens"], 3)


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.key = marker()
        self.success = b'{"type":"result","subtype":"success","is_error":false,"usage":{"input_tokens":3}}\n'

    def test_only_numeric_totals_survive(self):
        counts = session._seatbelt_receipt([b'{"type":"assistant","message":"private text"}\n',
                                            self.success[:8], self.success[8:]], self.key)
        self.assertEqual(counts, {"input_tokens": 3, "cached_input_tokens": 0, "output_tokens": 0})

    def test_refuse_secret_or_untrusted_diagnostics_without_publishing_partial_records(self):
        key = self.key.encode()
        message = b'{"type":"assistant","text":"' + key + b'"}\n'
        escaped = message.replace(b"synthetic", b"\\u0073ynthetic")
        error = b'{"type":"result","subtype":"error","is_error":true,"result":"unauthorized"}\n'
        for chunks in ([message[:36], message[36:], self.success], [escaped, self.success], [self.success, key],
                       [b'{"type":"error"}\n', self.success], [b'{"type":"assistant","error":"unauthorized"}\n', self.success],
                       [error], [self.success, self.success], [self.success[:-1]], [b"\xff\n"], [b"x" * (1 << 20), b"\n"],
                       [b'{"a":0,"a":1}\n', self.success], [b"not-json\n", self.success], []):
            with self.assertRaisesRegex(session.Refused, "authentication or output validation failed") as caught:
                session._seatbelt_receipt(chunks, self.key)
            self.assertNotIn(self.key, str(caught.exception))
            self.assertNotIn("unauthorized", str(caught.exception))
            self.assertIsNone(caught.exception.__context__)
