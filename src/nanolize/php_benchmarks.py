# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The benchmark generator for PHP (PHPUnit): the row ``php`` of ``benchmark_generators``.

Mirrors ``es_benchmarks.py``:
- Benchmark files are ``bench_<stem>.timed.php`` beside the leaf's designed PHPUnit tests.
- Executed inside the project's PHPUnit test runner via a temporary ``__NanolizeBench_<stem>Test.php``
  wrapper placed before each run and removed afterwards (``around`` / ``arm``).
- Slows the leaf's own PHP source files via ``php_slowdown.slow_tree`` and compares against the
  original marked at ``factor=0.0`` (``TrialMarks`` / ``php_slowdown.mark_tree``).
"""
from __future__ import annotations

import contextlib
import copy
import re
from pathlib import Path

from . import (
    design_static_php,
    languages,
    php_bench,
    php_knockout,
    php_modules,
    php_slowdown,
    prompts,
)
from .benchmark_generators import PHP, ROWS, Generator, Marked

RUNNER_PREFIXES = ("phpunit\\framework\\",)
MAX_NAMED = 10
MAX_NAME = 120

EXPLAINED = {
    "slowdown_not_detected": lambda said: prompts.render(
        "test_designer.feedback.benchmark.php.slowdown_not_detected",
        measured=prompts.render("test_designer.feedback.benchmark.slowdown_not_detected.measured",
                                times=said["times"], slowed=said["slowed"], allowed=said["allowed"])),
    "fails_on_original": lambda said: prompts.render(
        "test_designer.feedback.benchmark.php.fails_on_original", error=said["error"]),
    "no_function_bodies": lambda said: prompts.text("test_designer.feedback.benchmark.php.no_function_bodies"),
    "no_exclusive_source": lambda said: prompts.text("test_designer.feedback.benchmark.php.no_exclusive_source"),
    "not_reported": lambda said: prompts.text("test_designer.feedback.benchmark.php.not_reported"),
    "fails_when_slowed": lambda said: prompts.render(
        "test_designer.feedback.benchmark.php.fails_when_slowed", error=said["error"]),
    "too_slow_marked": lambda said: prompts.render(
        "test_designer.feedback.benchmark.php.too_slow_marked", limit=said["limit"]),
}
EXPLAINED_CLAIM = {
    "slowdown_not_detected": lambda said: prompts.render(
        "test_designer.feedback.benchmark.php.claim.slowdown_not_detected",
        measured=prompts.render("test_designer.feedback.benchmark.claim.slowdown_not_detected.measured",
                                times=said["times"], slowed=said["slowed"], allowed=said["allowed"])),
}


def record(template):
    """Benchmark record ``{"language": "php", "form": form}`` when ``template`` runs PHPUnit; else None."""
    try:
        return {"language": languages.PHP, "form": php_bench.form_of(template)} if template is not None else None
    except ValueError:
        return None


def taken_from_runner(content, path):
    """Detect PHPUnit imports or TestCase test classes inside a PHP benchmark file."""
    rec = php_modules.read(content, path)
    if not rec["complete"]:
        return [], False
    found = [item["name"] for item in rec["imports"]
             if item["name"].lower().startswith(RUNNER_PREFIXES)]
    tests = design_static_php.test_names(content, path) or []
    return list(dict.fromkeys(found)), bool(tests)


_BENCH_REF_RE = re.compile(r"bench_[a-z0-9_]+\.timed\.php")


def borrowed(content, path):
    """Reject a PHPUnit test file that includes/requires a ``bench_<name>.timed.php`` benchmark file."""
    tokens, _, complete, _, _ = php_knockout.tokenize(content)
    if complete:
        found = []
        for kind, value, _, _, _ in tokens:
            if kind == "string" and value and len(value) >= 2:
                inner = value[1:-1]
                if _BENCH_REF_RE.search(inner):
                    found.append(inner)
    else:
        found = re.findall(r"""['"]([^'"]*bench_[a-z0-9_]+\.timed\.php)['"]""", content)
    found = list(dict.fromkeys(found))
    return ["imports_benchmark_file", "imports: " + ", ".join(name[:MAX_NAME] for name in found[:MAX_NAMED])] if found else []


class Marks:
    """Marks a leaf's PHP files at factor=0.0 on one original arm during a benchmark trial and restores
    the exact original bytes afterwards."""

    def __init__(self, tree, unit):
        self.tree, self.unit = Path(tree), unit
        self.plain = None
        self.marked = None

    def on(self):
        self.plain = {name: (self.tree / name).read_bytes() for name in self.unit["slow"] if (self.tree / name).is_file()}
        if self.marked is None:
            Php._marked(self.tree, self.unit)
            self.marked = {name: (self.tree / name).read_bytes() for name in self.plain}
        else:
            for name, data in self.marked.items():
                (self.tree / name).write_bytes(data)

    def off(self):
        if self.plain is None:
            return
        for name, data in self.plain.items():
            (self.tree / name).write_bytes(data)
        self.plain = None


class TrialMarks(Marked):
    """Trial marks across both original arms (``original``, ``original_again``) for a PHP leaf."""

    def __init__(self, trees, unit):
        self.arms = [Marks(tree, unit) for tree in trees]

    def on(self):
        for arm in self.arms:
            arm.on()
        return None

    def off(self):
        for arm in self.arms:
            arm.off()


class Php(Generator):
    """Native PHPUnit benchmark generator for PHP leaves."""
    name = PHP
    needs_command = True
    count_files = False
    no_unit = "no_exclusive_source"

    def file_name(self, language, record=None):
        return php_bench.file_name("<name>")

    def is_file(self, path, leaf, language, record=None, place=None):
        from . import leaf_test_design
        directory = leaf_test_design._directory(leaf, place)
        name = path[len(directory):] if isinstance(path, str) and path.startswith(directory) else ""
        if not name or "/" in name:
            return False
        return php_bench.is_benchmark(name)

    def gate(self, test, leaf, tree, taken, record=None, place=None):
        from . import leaf_test_design as design
        reasons = []
        if not self.is_file(test["path"], leaf, test.get("language"), record, place) or test["path"] in taken \
                or (Path(tree) / test["path"]).exists():
            reasons.append("invalid_or_taken_path")
        elif design._traverses_symlink(tree, test["path"]):
            reasons.append("symlinked_path")
        static = design_static_php.static_reasons(test["content"], test["path"])
        reasons += [item for item in static if item not in ("no_test_function", "no_assertion")]
        named, tests = taken_from_runner(test["content"], test["path"])
        if tests:
            reasons.append("test_in_benchmark_file")
        if named:
            reasons += ["uses_test_runner", prompts.render(
                "test_designer.feedback.performance.uses_test_runner",
                names=", ".join(name[:MAX_NAME] for name in named[:MAX_NAMED]))]
        return reasons, False

    def benchmarks(self, test):
        from . import leaf_test_design as design
        fns = php_bench.functions(test["content"], test.get("path") or php_bench.file_name("bench"))
        if fns is None:
            return None
        found = []
        for name, comment, wrong in fns:
            lines = (comment or "").splitlines()
            claims = [line for line in lines if design.CLAIM_LINE.fullmatch(line)]
            found.append((name, "\n".join(line for line in lines if not design.CLAIM_LINE.fullmatch(line)), wrong,
                          design.CLAIM_LINE.fullmatch(claims[-1]).group(1) if claims else None))
        return found

    def check(self, template, name, leaf, path, device=None, record=None):
        from . import performance
        check = {key: copy.deepcopy(value) for key, value in template.items()
                 if key != "argv" and (device != "gpu" or key != "gpus")}
        if device == "cpu":
            check["env"] = {**check.get("env", {}), **performance.HIDDEN_DEVICES}
        return {**check, "name": name, "argv": [word.replace(php_bench.TEST_FILE, path) for word in template["argv"]],
                "inputs": sorted({*template.get("inputs", []), path}), "compare": "exit",
                **({"gpus": 1} if device == "gpu" else {})}

    def payload(self, language, record=None):
        return {"language": languages.PHP, "file": self.file_name(language, record), "runner": "phpunit"}

    def designer(self, language, light_seconds, performance, declared=False, runner=None):
        from . import performance as kernel
        wanted = (prompts.render("test_designer.performance.declared.php",
                                 max_benchmarks=str(performance.get("max_benchmarks", kernel.MAX_BENCHMARKS)))
                  if declared else prompts.text("test_designer.performance.php"))
        rules = prompts.render("test_designer.performance.php.rules",
                               tolerance_percent="%g" % performance["tolerance_percent"],
                               min_seconds="%g" % kernel.MIN_CALL_SECONDS, max_seconds="%g" % kernel.MAX_CALL_SECONDS,
                               max_cases=str(kernel.MAX_CASES), max_files=str(kernel.MAX_FILES),
                               light_seconds="%g" % light_seconds)
        written = prompts.render("test_designer.performance.phpunit", file=php_bench.file_name("<name>"))
        return wanted + "\n\n" + rules + "\n\n" + written

    def reviewer(self, language):
        return prompts.text("test_reviewer.performance.php")

    @staticmethod
    def _template(check):
        return {**check, "argv": [word.replace(check["_file"], php_bench.TEST_FILE) for word in check["argv"]]}

    def run(self, check, report, options):
        return php_bench.command(self._template(check), check["_file"], report, options)

    @contextlib.contextmanager
    def around(self, tree, check):
        template = self._template(check)
        try:
            php_bench.place(Path(tree), check["_file"], template)
        except ValueError:
            yield
            return
        try:
            yield
        finally:
            php_bench.remove(Path(tree), check["_file"], template)

    def units(self, tree, plan, leaf, files):
        from . import leaf_test_validity as validity
        sources = validity.knockout_sources(plan, tree, php=True).get(leaf) or ()
        names = [name for name in sources if php_knockout.is_source(name)]
        return {"language": languages.PHP, "slow": names}

    def changed(self, unit):
        return tuple((unit or {}).get("slow") or ())

    @staticmethod
    def _marked(tree, unit, factor=None):
        if factor is None:
            return php_slowdown.mark_tree(Path(tree), unit["slow"])
        return php_slowdown.slow_tree(Path(tree), unit["slow"], factor=factor)

    def slow(self, tree, modules, leaf, units, third):
        return None if self._marked(tree, units[leaf], third["slow"]) else "no_function_bodies"

    def trial_arms(self, trees, leaf, unit, third):
        if unit and unit.get("slow"):
            return TrialMarks([trees[name] for name in ("original", "original_again")], unit)
        return None

    def arm(self, tree, files):
        for item in files:
            php_bench.place(Path(tree), item["path"], item["check"])
            php_bench.remove(Path(tree), item["path"], item["check"])
        return None

    def sentences(self, claimed=False):
        return {**EXPLAINED, **(EXPLAINED_CLAIM if claimed else {})}


ROWS[PHP] = Php()
