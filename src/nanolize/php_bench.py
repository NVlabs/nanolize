# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Native PHP benchmark files: naming, static validation, temporary PHPUnit wrapper, and command.

Mirrors ``es_bench.py`` for PHP leaves tested under PHPUnit:
- Benchmark files are named ``bench_<stem>.timed.php`` beside the leaf's designed PHPUnit tests.
  PHPUnit does not auto-collect ``*.timed.php`` (only ``*Test.php``).
- Each file defines top-level/namespace ``function bench_<name>()`` (or ``function bench_<name>($data)``
  when a matching ``function setup_<name>()`` exists in the same file).
- For each timed run, ``place()`` writes a temporary PHPUnit wrapper ``__NanolizeBench_<stem>Test.php``
  beside the benchmark file (using the embedded ``assets/php_benchmark_runner.php``), and ``remove()``
  deletes it immediately after the run (via ``placed()``).
"""
from __future__ import annotations

import contextlib
import json
import os
import re
from pathlib import Path, PurePosixPath

from . import languages, php_knockout
from . import verification as core

PREFIX, SETUP = "bench_", "setup_"
REPORT = "NANOLIZE_BENCHMARK_REPORT"
OPTIONS = "NANOLIZE_BENCHMARK_OPTIONS"
RUNNER = Path(__file__).with_name("assets") / "php_benchmark_runner.php"
TEST_FILE = "{test_file}"
MAX_COMMENT = 2000
MAX_NAME = 200
RUNNERS = ("phpunit",)

_PHPUNIT_WRAPPER = '''<?php
declare(strict_types=1);
// Written by nanolize for one run: its benchmark runner around <<FILE>>. No file of the project.
final class <<CLASS>> extends \\PHPUnit\\Framework\\TestCase
{
    public function testNanolizeBenchmark(): void
    {
<<RUNNER>>
        $nanolizeRunBenchmark(__DIR__ . '/' . <<FILE_LITERAL>>);
        $this->assertTrue(true);
    }
}
'''


def form_of(template):
    """The designed test form for ``template`` if it starts PHPUnit; raises ValueError otherwise."""
    from . import leaf_test_design
    form = leaf_test_design.form_of(template)
    if form is None or form["runner"] not in RUNNERS:
        raise ValueError("the command for one designed test file does not start PHPUnit: a PHP benchmark file runs under PHPUnit")
    return form


def file_name(stem):
    """Benchmark file name for lower-case ``stem``: ``bench_<stem>.timed.php``."""
    return languages.get(languages.PHP).designed_name("benchmark", stem)


def pattern():
    """Regex matching a PHP benchmark file's basename."""
    return re.escape(file_name("{stem}")).replace(re.escape("{stem}"), "[a-z0-9_]+")


def is_benchmark(path):
    """Whether ``path`` is named as a PHP benchmark file."""
    return bool(re.fullmatch(pattern(), PurePosixPath(str(path)).name))


def _class_name(test_file):
    """Valid PHPUnit TestCase class name matching the wrapper's basename, guaranteed not to collide
    with lowercase ``<name>Test.php`` designer tests."""
    stem = PurePosixPath(str(test_file)).name
    if stem.lower().endswith(".timed.php"):
        stem = stem[:-len(".timed.php")]
    elif stem.lower().endswith(".php"):
        stem = stem[:-4]
    safe = re.sub(r"[^A-Za-z0-9_]", "_", stem) or "bench"
    return "__NanolizeBench_" + safe + "Test"


def runner_file(test_file):
    """Path of the temporary PHPUnit wrapper test file placed beside ``test_file`` for one run."""
    path = PurePosixPath(str(test_file))
    return str(path.with_name(_class_name(test_file) + ".php"))


def _php_single_quote(value):
    """Single-quoted PHP string literal (no variable or ``{$expr}`` interpolation)."""
    return "'" + str(value).replace("\\", "\\\\").replace("'", "\\'") + "'"


def runner_text(test_file):
    """Source code of the temporary PHPUnit TestCase wrapper executing ``test_file``."""
    name = PurePosixPath(str(test_file)).name
    cls = _class_name(test_file)
    runner_body = "\n".join("        " + line if line else ""
                            for line in RUNNER.read_text(encoding="utf-8").rstrip("\n").splitlines())
    text = _PHPUNIT_WRAPPER
    for mark, value in (("CLASS", cls), ("FILE_LITERAL", _php_single_quote(name)), ("FILE", name), ("RUNNER", runner_body)):
        text = text.replace("<<" + mark + ">>", value)
    return text


def _target(tree, test_file):
    name = runner_file(test_file)
    target = Path(tree) / name
    inside = Path(tree).resolve()
    if os.path.isabs(name) or ".." in PurePosixPath(name).parts or inside not in (target.parent.resolve(), *target.parent.resolve().parents):
        raise ValueError("the test file of a benchmark's run is written inside the tree: " + name + " leads out of it")
    return name, target


def place(tree, test_file, template):
    """Write the temporary PHPUnit wrapper beside ``test_file`` in ``tree`` and return its relative path."""
    form_of(template)
    name, target = _target(tree, test_file)
    if target.is_symlink() or target.is_file():
        target.unlink()
    elif target.is_dir():
        import shutil
        shutil.rmtree(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(runner_text(test_file), encoding="utf-8")
    return name


def remove(tree, test_file, template):
    """Delete the temporary PHPUnit wrapper beside ``test_file`` in ``tree``."""
    form_of(template)
    _, target = _target(tree, test_file)
    if target.is_symlink() or target.is_file():
        target.unlink()
        return True
    return False


@contextlib.contextmanager
def placed(tree, test_file, template):
    """Context manager placing and removing the temporary PHPUnit wrapper around one benchmark run."""
    name = place(tree, test_file, template)
    try:
        yield name
    finally:
        remove(tree, test_file, template)


def slowdown(report):
    """Read ``slowdown`` map ({file: factor}) written by the PHP benchmark runner into ``report``."""
    from . import performance
    try:
        if Path(report).stat().st_size > performance.MAX_REPORT_BYTES:
            return {}
        found = json.loads(Path(report).read_text(encoding="utf-8")).get("slowdown")
    except (OSError, ValueError, RecursionError, AttributeError):
        return {}
    right = isinstance(found, dict) and all(
        isinstance(name, str) and isinstance(factor, (int, float)) and not isinstance(factor, bool) and factor >= 0
        for name, factor in found.items())
    return dict(found) if right else {}


def command(template, test_file, report, options):
    """Build ``{"argv", "env"}`` for one PHPUnit run of ``test_file``."""
    form_of(template)
    if not os.path.isabs(str(report)):
        raise ValueError("a benchmark's report is named by its whole path: the run's directory is the tree")
    runner, cases = runner_file(test_file), str(report) + ".cases"
    argv = [runner if word == str(test_file) else word.replace(TEST_FILE, runner).replace(core.JUNIT_PATH, cases)
            for word in template["argv"]]
    if runner not in " ".join(argv):
        raise ValueError("the command for one designed test file names no " + TEST_FILE)
    return {"argv": argv, "env": {**(template.get("env") or {}), REPORT: str(report),
                                  OPTIONS: json.dumps(options, sort_keys=True)}}


def _comment(text, start):
    """Comment lines (``//`` or ``/* ... */``) directly above offset ``start``."""
    lines = text[:text.rfind("\n", 0, start) + 1].splitlines()
    found = []
    while lines and lines[-1].strip().startswith("//"):
        found.insert(0, lines.pop().strip()[2:].strip())
    if not found and lines and lines[-1].strip().endswith("*/"):
        while lines:
            line = lines.pop().strip()
            found.insert(0, line)
            if line.startswith("/*"):
                break
        else:
            return None
        found = [re.sub(r"^/\*+|\*+/$", "", line).strip().lstrip("*").strip() for line in found]
    said = "\n".join(line for line in found if line).strip()
    return said[:MAX_COMMENT] or None


def _parse_params(tokens, close, open_paren):
    """Parse PHP parameter list starting at ``open_paren``: returns ``[(var_name, variadic, default)]``
    or None if malformed."""
    end = close[open_paren]
    params = []
    k = open_paren + 1
    while k < end:
        variadic = False
        default = False
        var_name = None
        while k < end and not (tokens[k][0] == "punct" and tokens[k][1] == ","):
            tok = tokens[k]
            if tok[0] == "punct" and tok[1] == "...":
                variadic = True
            elif tok[0] == "punct" and tok[1] == "=":
                default = True
            elif tok[0] == "var" and var_name is None and not default:
                var_name = tok[1].lstrip("$")
            elif tok[0] == "punct" and tok[1] in ("(", "[", "#[", "{") and k in close:
                k = close[k]
            k += 1
        if var_name is None:
            return None
        params.append((var_name, variadic, default))
        k += 1
    return params


def _body_has_yield(tokens, close, open_brace):
    from . import php_slowdown
    return php_slowdown._is_generator(tokens, close, open_brace, close[open_brace])


def functions(text, path="bench.timed.php"):
    """Extract top-level/namespace ``bench_*`` functions from PHP ``text``:
    ``[(name, comment_or_none, wrong_or_none)]``, or None if ``text`` does not tokenize cleanly."""
    tokens, close, complete, _, _ = php_knockout.tokenize(text)
    if not complete:
        return None
    n = len(tokens)
    open_of = php_knockout._open_map(close)
    containers = []
    braced_ns = []
    benches = []
    setups = {}
    j = 0
    while j < n:
        while containers and j > containers[-1]:
            containers.pop()
        while braced_ns and j > braced_ns[-1]:
            braced_ns.pop()
        tok = tokens[j]
        word = tok[1].lower() if tok[0] == "name" else None
        prev_punct = tokens[j - 1][1] if j > 0 and tokens[j - 1][0] == "punct" else None

        if word == "namespace" and prev_punct not in ("->", "?->", "::"):
            k = j + 1
            while k < n and not (tokens[k][0] == "punct" and tokens[k][1] in ("{", ";")):
                k += 1
            if k < n and tokens[k][0] == "punct" and tokens[k][1] == "{" and k in close:
                braced_ns.append(close[k])
            j = k + 1
            continue

        if word in ("class", "interface", "trait", "enum") and not containers and prev_punct not in ("->", "?->", "::"):
            k = j + 1
            if word == "class" and php_knockout._is_anonymous_class(tokens, open_of, j):
                if k < n and tokens[k][0] == "punct" and tokens[k][1] == "(" and k in close:
                    k = close[k] + 1
            while k < n and not (tokens[k][0] == "punct" and tokens[k][1] in ("{", ";")):
                if tokens[k][0] == "punct" and tokens[k][1] == "(" and k in close:
                    k = close[k] + 1
                else:
                    k += 1
            if k < n and tokens[k][0] == "punct" and tokens[k][1] == "{" and k in close:
                containers.append(close[k])
            j = k + 1
            continue

        if word == "function" and not containers and prev_punct not in ("->", "?->", "::"):
            k = j + 1
            if k < n and tokens[k][0] == "punct" and tokens[k][1] == "&":
                k += 1
            if k < n and tokens[k][0] == "name" and k + 1 < n and tokens[k + 1][0] == "punct" and tokens[k + 1][1] == "(" and (k + 1) in close:
                fn_name = tokens[k][1]
                params = _parse_params(tokens, close, k + 1)
                m = close[k + 1] + 1
                while m < n and not (tokens[m][0] == "punct" and tokens[m][1] in ("{", ";")):
                    if tokens[m][0] == "punct" and tokens[m][1] == "(" and m in close:
                        m = close[m] + 1
                    else:
                        m += 1
                if m < n and tokens[m][0] == "punct" and tokens[m][1] == "{" and m in close:
                    is_gen = _body_has_yield(tokens, close, m)
                    entry = (tok[2], fn_name, params, is_gen)
                    if fn_name.startswith(PREFIX):
                        benches.append(entry)
                    elif fn_name.lower().startswith(SETUP):
                        setups[fn_name.lower()] = entry
                    j = close[m] + 1
                    continue
        j += 1

    def check_form(params, is_gen, allow_data):
        if is_gen:
            return False, "is a generator"
        if params is None:
            return False, "has malformed parameters"
        plain = not any(variadic or default for _, variadic, default in params)
        takes = plain and [name for name, _, _ in params] == ["data"]
        right = plain and (not params or (allow_data and takes))
        return takes, None if right else "has parameters" + (" other than $data" if allow_data else "")

    found = []
    for start, name, params, is_gen in benches:
        takes, wrong = check_form(params, is_gen, True)
        if len(name) > MAX_NAME:
            wrong = "has a name of more than %d characters" % MAX_NAME
        setup = setups.get((SETUP + name[len(PREFIX):]).lower())
        if wrong is None and setup is not None:
            setup_wrong = check_form(setup[2], setup[3], False)[1]
            if setup_wrong is not None:
                wrong = "has a setup_ function that " + setup_wrong
        if wrong is None and takes != (setup is not None):
            wrong = ("takes $data, and the file defines no setup_ function of its name" if setup is None
                     else "has a setup_ function and does not take $data")
        found.append((name, _comment(text, start), wrong))
    return found


KINDS = ("benchmark",)


def cases(kind, text, path="bench.timed.php"):
    if kind not in KINDS:
        raise ValueError("PHP designed files of this toolkit are benchmark files: kind must be benchmark")
    tokens, close, complete, _, _ = php_knockout.tokenize(text)
    if not complete:
        return []
    fn_lines = {}
    for idx, tok in enumerate(tokens):
        if tok[0] == "name" and tok[1].lower() == "function" and idx + 1 < len(tokens):
            nxt = idx + 2 if tokens[idx + 1][0] == "punct" and tokens[idx + 1][1] == "&" else idx + 1
            if nxt < len(tokens) and tokens[nxt][0] == "name":
                fn_lines.setdefault(tokens[nxt][1], tok[4])
    return [{"name": name, "sentence": comment or "", "line": fn_lines.get(name)}
            for name, comment, _ in functions(text, path) or ()]


def check_file(kind, text, path="bench.timed.php"):
    if kind not in KINDS:
        raise ValueError("PHP designed files of this toolkit are benchmark files: kind must be benchmark")
    found = functions(text, path)
    if found is None:
        return ["It is not read to its end: missing <?php or an unclosed string, heredoc, comment or bracket"]
    reasons = ["%s %s" % (name, wrong) for name, _, wrong in found if wrong is not None]
    if not any(wrong is None for _, _, wrong in found):
        reasons.insert(0, "It defines no benchmark function the runner can time (function bench_<name>() { ... }, "
                          "with setup_<name> beside it where it takes $data)")
    return reasons
