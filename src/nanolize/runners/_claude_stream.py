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


def _exchange(process, data, deadline):
    """Pump the prompt and bounded JSONL concurrently, including a final wait for exit."""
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
                        process.stdin.close()
                    continue
                block = os.read(key.fd, 65536)
                if not block:
                    poll.unregister(key.fd)
                    continue
                size += len(block)
                if size > _LIMIT:
                    raise ValueError
                buffer.extend(block)
                if b"\n" not in block:
                    continue
                lines = buffer.split(b"\n")
                buffer = lines.pop()
                yield from lines
        if buffer:
            raise ValueError
        process.wait(timeout=max(0, deadline - time.monotonic()))


def _object(raw, key):
    value = records.loads_strict(raw.decode("utf-8"))
    if (not isinstance(value, dict) or key.encode() in raw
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
        result["result"] = json.dumps(_object(event["result"].encode(), key))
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


def run(argv, workspace, text, log, env, deadline, adapter, model, handoff, tool_free=False):
    """Spawn once with no inherited descriptors, login keeper or raw diagnostic channel."""
    if argv[:2] != ["/usr/bin/sandbox-exec", "-f"] or not env.get("ANTHROPIC_API_KEY"):
        raise session.Refused("Seatbelt launcher or credential missing")
    if tool_free and (argv.count("--tools") != 1 or argv[argv.index("--tools") + 1:][:1] != [""]
                      or "--dangerously-skip-permissions" in argv):
        raise session.Refused("Seatbelt smoke call requires tools disabled")
    if time.monotonic() >= deadline:
        raise session.Refused("Seatbelt deadline expired before launch")
    try:
        with subprocess.Popen(argv, cwd=workspace, env=env, start_new_session=True, close_fds=True,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
            try:
                lines = _exchange(proc, text.encode(), deadline)
                code, answer, events = _receive(lines, env["ANTHROPIC_API_KEY"], adapter, model, handoff,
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
