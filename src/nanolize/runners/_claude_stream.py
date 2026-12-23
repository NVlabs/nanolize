# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Private Seatbelt transport. Never write an authenticated CLI's raw streams to disk."""
import json
import math
import os
import re
import selectors
import subprocess
import time

from .. import execution_backends as processes
from .. import records
from . import _claude_session as session

_LIMIT = 16 << 20
_PLANS = {"max": "Claude Max", "pro": "Claude Pro"}


def _metadata(account, organization, *, nullable=False):
    for field in ("email", organization):
        if field not in account or (nullable and account[field] is None):
            continue
        value = _identifier(account[field])
        if value != value.strip() or not value.isprintable():
            raise ValueError
        if field == "email" and not re.fullmatch(r"[^@\s]+@[^@\s]+", value):
            raise ValueError


def _status(raw):
    """Reduce local CLI status to the expected plan. Even a mixed login can say claude.ai."""
    status = _object(raw, None)
    allowed = {"loggedIn", "authMethod", "storedClaudeAiLogin", "apiProvider", "subscriptionType",
               "email", "orgId", "orgName", "analyticsDisabled", "projectsDirectory", "configDirectory",
               "loginExpiresAt", "consoleProfileSignInOffered", "planTier"}
    if (status.keys() - allowed or status.get("loggedIn") is not True or status.get("storedClaudeAiLogin") is not True
            or status.get("authMethod") != "claude.ai" or status.get("apiProvider") != "firstParty"
            or not isinstance(status.get("subscriptionType"), str) or status["subscriptionType"] not in _PLANS):
        raise ValueError
    if "planTier" in status:
        tiers = ("pro",) if status["subscriptionType"] == "pro" else ("max_other", "max_5x", "max_20x")
        if status["planTier"] not in tiers:
            raise ValueError
    # The status command emits nulls when the profile has no display information.
    _metadata(status, "orgName", nullable=True)
    return _PLANS[status["subscriptionType"]]


def _subscription(line, plan):
    """Local CLI metadata only. Never retain the response or infer remote entitlement."""
    event = _object(line, None)
    if "error" in event or event.get("is_error", False) is not False:
        raise ValueError
    if event.get("type") == "system" and event.get("subtype") == "ui_invalidate":
        return False
    response = event["response"]
    if (event["type"] != "control_response" or response["request_id"] != "nanolize-init"
            or response["subtype"] != "success" or "error" in response or response.get("is_error", False) is not False):
        raise ValueError
    account = response["response"]["account"]
    if (not isinstance(account, dict) or account.keys() - {"apiProvider", "subscriptionType", "email", "organization"}
            or account.get("apiProvider") != "firstParty" or plan not in _PLANS.values()
            or account.get("subscriptionType") != plan):
        raise ValueError
    _metadata(account, "organization")
    return True


def _exchange(process, data, deadline, plan=None, *, limit=_LIMIT):
    """Pump the prompt and bounded JSONL concurrently, including a final wait for exit."""
    initializing = plan is not None
    if initializing:
        request = {"type": "control_request", "request_id": "nanolize-init", "request": {"subtype": "initialize"}}
        pending = memoryview((json.dumps(request) + "\n").encode())
    else:
        pending = memoryview(data)
    size, buffer = 0, bytearray()
    with selectors.DefaultSelector() as poll:
        for stream in (process.stdin, process.stdout):
            os.set_blocking(stream.fileno(), False)
        poll.register(process.stdout, selectors.EVENT_READ)
        poll.register(process.stdin, selectors.EVENT_WRITE)
        while poll.get_map():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError
            for key, _ in poll.select(remaining):
                if key.fileobj is process.stdin:
                    if pending:
                        pending = pending[os.write(key.fd, pending[:16384]):]
                    if not pending:
                        poll.unregister(key.fd)
                        if not initializing:
                            process.stdin.close()
                    continue
                block = os.read(key.fd, 65536)
                if not block:
                    poll.unregister(key.fd)
                    continue
                size += len(block)
                if size > limit:
                    raise ValueError
                buffer.extend(block)
                if b"\n" not in block:
                    continue
                lines = buffer.split(b"\n")
                del block
                buffer = lines.pop()
                lines.reverse()
                while lines:
                    if not initializing:
                        yield lines.pop()
                    elif _subscription(lines.pop(), plan):
                        # Release the prompt only after the matching startup reply.
                        if pending:
                            raise ValueError
                        initializing = False
                        user = {"type": "user", "message": {"role": "user", "content": data.decode()}}
                        pending = memoryview((json.dumps(user) + "\n").encode())
                        poll.register(process.stdin, selectors.EVENT_WRITE)
        if buffer or initializing:
            raise ValueError
        process.wait(timeout=max(0, deadline - time.monotonic()))


def _object(raw, key):
    value = records.loads_strict(raw.decode("utf-8"))
    if not isinstance(value, dict):
        raise ValueError
    if key is not None and (not key or key.encode() in raw
                            or json.dumps(key)[1:-1] in json.dumps(value, allow_nan=False)):
        raise ValueError
    return value


def _identifier(value):
    if not isinstance(value, str) or not value or len(value) > 256:
        raise ValueError
    return value


def _content(message):
    """Retain just the fields read by session.read for commands, tools and references."""
    content = message.get("content", [])
    if isinstance(content, str):
        return
    for item in content:
        if item["type"] == "tool_use":
            name, given = _identifier(item["name"]), item["input"]
            if not isinstance(given, dict):
                raise ValueError
            fields = ("command", "run_in_background") if name == "Bash" else session.READING.get(name, ())
            for field in fields:
                if field in given and type(given[field]) is not (bool if field == "run_in_background" else str):
                    raise ValueError
            yield {"type": "tool_use", "name": name, "id": _identifier(item["id"]),
                   "input": {field: given[field] for field in fields if field in given}}
        elif item["type"] == "tool_result":
            error = item.get("is_error", False)
            status = re.search(r"Exit code (\d+)", session._text(item.get("content"))) if error else None
            if type(error) is not bool or status and len(status[1]) > 10:
                raise ValueError
            yield {"type": "tool_result", "tool_use_id": _identifier(item["tool_use_id"]), "is_error": error,
                   "content": status.group() if status else ""}


def _project(event, adapter, model, key):
    kind = event["type"]
    if kind != "result" and ("error" in event or event.get("is_error", False) is not False):
        raise ValueError
    if kind == "system":
        if event["subtype"] == "init":
            if event["model"] != model:
                raise ValueError
            return {"type": kind, "subtype": "init", "model": model}
        if event["subtype"] == "thinking_tokens":
            return {"type": kind, "subtype": "thinking_tokens",
                    "estimated_tokens_delta": session._count(event["estimated_tokens_delta"])}
        return None
    if kind in ("assistant", "user"):
        message = event["message"]
        kept = {"content": list(_content(message))}
        if kind == "assistant" and "usage" in message:
            kept.update(id=_identifier(message["id"]), usage=_usage({"usage": message["usage"]}))
        return {"type": kind, "message": kept}
    if (kind != "result" or type(event.get("is_error")) is not bool
            or not session.usage(session._counts(event))["input_tokens"]):
        raise ValueError
    failed = event["is_error"]
    if failed:
        if not event["subtype"].startswith("error"):
            raise ValueError
    elif event["subtype"] != "success" or "error" in event:
        raise ValueError
    result = {"type": kind, "subtype": "error" if failed else "success", "is_error": failed,
              "usage": _usage(event, final=True)}
    if "num_turns" in event:
        if type(event["num_turns"]) is not int or event["num_turns"] != 1:
            raise ValueError
        result["num_turns"] = 1
    if "total_cost_usd" in event:
        cost = event["total_cost_usd"]
        if type(cost) not in (int, float) or not 0 <= cost < math.inf:
            raise ValueError
        result["total_cost_usd"] = cost
    if adapter == "controller" and not failed:
        if not isinstance(event.get("result"), str):
            raise ValueError
        answer = _object(event["result"].encode(), key)
        if key is None and answer != {"answer": "ok"}:
            raise ValueError
        result["result"] = json.dumps(answer)
    return result


def _usage(event, *, final=False):
    names = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")
    fields = names
    rows = [event.get("usage")]
    if event.get("modelUsage"):
        fields = ("inputTokens", "cacheCreationInputTokens", "cacheReadInputTokens", "outputTokens")
        rows = event["modelUsage"].values()
    for row in rows:
        if not isinstance(row, dict) or final and (fields[0] not in row or fields[-1] not in row):
            raise ValueError
        for name in fields:
            if name in row and (type(row[name]) is not int or row[name] < 0):
                raise ValueError
    counts = session._counts(event)
    return dict(zip(names, counts.values()))


def _receive(lines, key, adapter, model, handoff, *, tool_free=False):
    """Keep the terminal event and role answer private until validation and successful exit."""
    if key is None and (not tool_free or adapter != "controller" or handoff is not None):
        raise ValueError
    output, result, stopped = [], None, False
    try:
        for line in lines:
            if result is not None:
                raise ValueError
            raw = _object(line, key)
            event = _project(raw, adapter, model, key)
            if event is None:
                continue
            if tool_free:
                if event.get("subtype") == "init" and (raw.get("tools") != [] or raw.get("mcp_servers", [])):
                    raise ValueError
                content = raw.get("message", {}).get("content", [])
                if isinstance(content, list) and any("tool" in part["type"] for part in content):
                    raise ValueError
                if event["type"] == "result" and ("num_turns" not in event or "total_cost_usd" not in event):
                    raise ValueError
            if (event.get("subtype") == "init") != (not output):
                raise ValueError
            if key is None:
                # No secret to match against. Only the pinned model, numeric totals and
                # fixed smoke answer may survive. Discard even CLI-supplied message IDs.
                if event.get("subtype") == "init" and raw.get("apiKeySource") != "none":
                    raise ValueError
                if event["type"] in ("assistant", "user"):
                    continue
            if event["type"] == "result":
                result = event
            else:
                output.append(event)
    except (TimeoutError, subprocess.TimeoutExpired):
        stopped = True
    code, answer = 124, None
    if not stopped:
        if result is None:
            raise ValueError
        code = 1 if result["is_error"] else 0
        if adapter == "role" and code == 0:
            from .claude_role import _answer
            data = _answer(handoff / "answer.json", independent=True)
            if not data:
                raise ValueError
            answer = json.dumps(_object(data, key)).encode()
        output.append(result)
    return code, answer, "".join(json.dumps(row) + "\n" for row in output)


def _stop(process):
    # Use the same identity-checked descendant cleanup as the native canary.
    # On Darwin, signalling a group after its leader exited can report EPERM.
    if process.returncode is None:
        try:
            record = processes.process_identity(process.pid)
            if record and not processes.terminate_owned_processes(record)["stopped"]:
                raise session.Refused("Incomplete Seatbelt process cleanup")
        finally:
            if process.poll() is None:
                process.kill()
            process.wait(timeout=3)


def _native_environment(env):
    return (env.get("CLAUDE_CODE_SAFE_MODE") == "1"
            and not any(name.startswith(("ANTHROPIC_", "CLAUDE_CODE_OAUTH_")) for name in env))


def _native_plan(prefix, executable, workspace, env, deadline):
    """Check the offline billing route without sending a prompt or persisting CLI output."""
    now = time.monotonic()
    if prefix[:2] != ["/usr/bin/sandbox-exec", "-f"] or not _native_environment(env) or now >= deadline:
        raise session.Refused("Invalid native Claude status preflight")
    argv = [*prefix, str(executable), "auth", "status", "--json"]
    end = min(deadline, now + 3)
    try:
        with subprocess.Popen(argv, cwd=workspace, env=env, start_new_session=True, close_fds=True,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
            try:
                plan = _status(b"\n".join(_exchange(proc, b"", end, limit=16384)))
                if proc.returncode == 0 and time.monotonic() < end:
                    return plan
            finally:
                _stop(proc)
    except (OSError, ValueError, TypeError, RecursionError, OverflowError, subprocess.SubprocessError):
        pass
    raise session.Refused("Missing or ambiguous native Claude subscription status")


def run(argv, workspace, text, log, env, deadline, adapter, model, handoff, tool_free=False, plan=None):
    """Spawn once with no inherited descriptors, login keeper or raw diagnostic channel."""
    if argv[:2] != ["/usr/bin/sandbox-exec", "-f"] or (plan is None and not env.get("ANTHROPIC_API_KEY")):
        raise session.Refused("Seatbelt launcher or credential missing")
    if plan is not None:
        if (not tool_free or adapter != "controller" or handoff is not None or "--bare" in argv
                or "--restricted" not in argv or not _native_environment(env) or plan not in _PLANS.values()
                or argv.count("--input-format") != 1 or argv[argv.index("--input-format") + 1:][:1] != ["stream-json"]):
            raise session.Refused("Invalid native Claude preflight")
    if tool_free and (argv.count("--tools") != 1 or argv[argv.index("--tools") + 1:][:1] != [""]
                      or "--dangerously-skip-permissions" in argv):
        raise session.Refused("Seatbelt smoke call requires tools disabled")
    if time.monotonic() >= deadline:
        raise session.Refused("Seatbelt deadline expired before launch")
    try:
        with subprocess.Popen(argv, cwd=workspace, env=env, start_new_session=True, close_fds=True,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
            try:
                lines = _exchange(proc, text.encode(), deadline, plan)
                code, answer, events = _receive(lines, env.get("ANTHROPIC_API_KEY"), adapter, model, handoff,
                                                tool_free=tool_free)
                if not code and proc.returncode != 0:
                    raise ValueError
            finally:
                _stop(proc)
        session.write(log, events)
        return code, code == 124, answer
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError, OverflowError,
            subprocess.SubprocessError):
        # Strict JSON diagnostics may contain untrusted data, even in exception chains.
        pass
    raise session.Refused("Seatbelt startup, authentication or output validation failed")
