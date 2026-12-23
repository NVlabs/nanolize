# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Read-only test-node/import evidence; never collect, import or run target tests."""

from __future__ import annotations

import ast
import re
import tomllib
from pathlib import Path

from . import design_static_es, design_static_php, ecosystems, es_modules, languages, php_modules
from . import verification as legacy

LIMITATIONS = [
    "Static imports are review evidence, not proof of executed coverage; dynamic imports and transitive helpers may be missing.",
    "Shared modules do not establish use of every capability owning that file.",
    "No target module, pytest collector, conftest or repository command was executed.",
]
MAX_NODES = 1000
MAX_SOURCE_BYTES = 2 * 1024 * 1024


def _es(source: str) -> bool:
    """Whether a test source is a file of an ES-module project (a declaration file runs nothing)."""
    return ecosystems.is_source(source, ecosystems.NODE)


def _php(source: str) -> bool:
    """Whether a test source is a PHP file."""
    return ecosystems.is_source(source, ecosystems.PHP)


def designed(source: str):
    """(language, kind) where a test source is a designed file of a compiled language by its name
    (languages.designed: ``test_<name>.cpp``, ``<name>_test.go``, a scenario or a benchmark file) and the
    compiled toolkit builds files of that kind for the language; else None. Such a file is a test node
    like a Python or an ES file. Nothing is read from it for the scope: what it includes or imports is
    resolved by a build shell, not by its text, so it has no static imports to hold against retired
    source, and its mapping is its check's own declaration."""
    language, kind = languages.designed(source)
    return (language, kind) if kind is not None and languages.generator(language, kind) == "compiled" else None


def node_source(node: str) -> str:
    """Validate the repository-relative source part of a node ID: ``path.py::Class::test`` of pytest,
    ``path.test.ts::suite > test`` of a test file of an ES-module project, or ``path/test_x.cpp::case`` of a
    designed file of a compiled language (designed)."""
    if not isinstance(node, str) or not node or "\x00" in node or "\\" in node:
        raise ValueError("test_nodes must contain repository-local Python node IDs")
    source = node.split("::", 1)[0]
    path = Path(source)
    if path.is_absolute() or ".." in path.parts or ":" in source \
            or not (path.suffix == ".py" or _es(source) or _php(source) or designed(source) is not None):
        raise ValueError("test_nodes must remain inside the repository and name Python files, or TypeScript, "
                         "JavaScript or PHP files")
    if any(not part for part in node.split("::")):
        raise ValueError("test_nodes cannot have empty node selectors")
    return path.as_posix()


def _read(root: Path, source: str) -> str:
    source = legacy._input_path(root, source)
    path = root / source
    if not path.is_file() or path.stat().st_size > MAX_SOURCE_BYTES:
        raise ValueError("Test scope source must be a bounded regular file: " + source)
    return path.read_text(encoding="utf-8")


def _aliases(root: Path) -> dict[str, str]:
    """Read literal setuptools package_dir declarations without executing setup.py."""
    aliases = {}
    setup = root / "setup.py"
    if setup.is_file():
        try:
            tree = ast.parse(_read(root, "setup.py"))
            constants = {}
            for node in tree.body:
                if isinstance(node, ast.Assign):
                    try:
                        value = ast.literal_eval(node.value)
                    except (ValueError, TypeError):
                        continue
                    for target in node.targets:
                        if isinstance(target, ast.Name):
                            constants[target.id] = value
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                if getattr(node.func, "id", getattr(node.func, "attr", None)) != "setup":
                    continue
                for keyword in node.keywords:
                    if keyword.arg == "package_dir":
                        value = (
                            constants.get(keyword.value.id)
                            if isinstance(keyword.value, ast.Name)
                            else ast.literal_eval(keyword.value)
                        )
                        if isinstance(value, dict):
                            aliases.update(value)
        except (OSError, UnicodeError, SyntaxError, ValueError, TypeError):
            pass
    if (root / "pyproject.toml").is_file():
        try:
            project = tomllib.loads(_read(root, "pyproject.toml"))
            value = project.get("tool", {}).get("setuptools", {}).get("package-dir", {})
            if isinstance(value, dict):
                aliases.update(value)
        except (OSError, UnicodeError, ValueError, TypeError):
            pass
    return {
        key: value
        for key, value in aliases.items()
        if isinstance(key, str)
        and (not key or re.fullmatch(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*", key))
        and isinstance(value, str)
        and not Path(value).is_absolute()
        and ".." not in Path(value).parts
        and "\\" not in value
    }


def _php_symbols(root: Path, plan: dict) -> dict[str, set[str]]:
    """Map lower-cased PHP FQCN/function names declared in ``plan['inventory']`` to their paths."""
    php_files = [source for source in plan["inventory"] if _php(source)]
    if not php_files:
        return {}
    index, _ = php_modules.symbol_index(root, php_files, max_bytes=MAX_SOURCE_BYTES)
    return {key: {entry["path"] for entry in entries} for key, entries in index.items()}


def _modules(root: Path, plan: dict) -> dict[str, set[str]]:
    result = {}
    aliases = {"": "src", **_aliases(root)}
    for source in plan["inventory"]:
        if not source.endswith(".py"):
            continue
        mappings = [("", source)]
        for name, directory in aliases.items():
            prefix = Path(directory).as_posix().rstrip("/") + "/"
            if source.startswith(prefix):
                mappings.append((name, source[len(prefix) :]))
        for prefix, filename in mappings:
            parts = list(Path(filename).with_suffix("").parts)
            if parts[-1] == "__init__":
                parts.pop()
            module = ".".join(([prefix] if prefix else []) + parts)
            if module:
                result.setdefault(module, set()).add(source)
    return result


def _nodes(check: dict, root: Path) -> list[str]:
    if "test_nodes" in check:
        value = check["test_nodes"]
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise ValueError("test_nodes must be a list of node IDs")
        nodes = list(value)
    else:
        argv = check["argv"]
        program = legacy.pytest_program(argv)
        # A command that is no pytest's and names test files of an ES-module or PHP project: those files.
        nodes = [arg for arg in argv if program is None
                 and (ecosystems.is_test_name(arg, ecosystems.NODE) or ecosystems.is_test_name(arg, ecosystems.PHP))
                 and not Path(arg).is_absolute() and ".." not in Path(arg).parts and (root / arg).is_file()]
        if legacy.is_compiled(argv):
            # A command of the compiled toolkit: the designed files it builds, as the toolkit reads its words.
            try:
                from . import compiled
                nodes = [file for file in compiled.parse_command(argv)["files"] if designed(file) is not None]
            except ValueError:
                nodes = []
        if program is not None:
            for arg in argv[program + 1:]:
                if arg.startswith("-"):
                    continue
                source = arg.split("::", 1)[0]
                if source.endswith(".py"):
                    nodes.append(arg)
                elif (
                    (root / source).is_dir()
                    and not Path(source).is_absolute()
                    and ".." not in Path(source).parts
                ):
                    legacy._input_path(root, source)
                    for p in (root / source).rglob("*.py"):
                        nodes.append(p.relative_to(root).as_posix())
                        if len(nodes) > MAX_NODES:
                            raise ValueError("Test scope inspection exceeds the 1000-node limit")
    if len(nodes) > MAX_NODES:
        raise ValueError("Test scope inspection exceeds the 1000-node limit")
    for node in nodes:
        node_source(node)
    return sorted(set(nodes))


def parsed(text: str, source: str):
    """What _imports reads of a test source: Python's syntax tree, for a file of an ES-module project its
    record (es_modules.read) and the tests it holds, for a PHP file its parsed PHPUnit test names, or for
    a designed file of a compiled language the names of its cases where its toolkit reads them from the text."""
    found = None if source.endswith(".py") or _es(source) or _php(source) else designed(source)
    if found is not None:
        return {"compiled": found[0], "cases": _compiled_cases(found[0], found[1], text)}
    if _php(source):
        return {"php": True, "record": php_modules.read(text, source), "tests": design_static_php.test_names(text, source)}
    if not _es(source):
        return ast.parse(text)
    return {"record": es_modules.read(text, source), "tests": design_static_es.test_names(text, source)}


def _compiled_cases(language: str, kind: str, text: str):
    """The names of the cases the designed file ``text`` registers, as its language's toolkit reads them
    without compiling (cases), or None where this installation's toolkit cannot say."""
    try:
        from . import compiled
        read = getattr(compiled.toolkit(language), "cases", None)
        return None if read is None else [str(case["name"]) for case in read(kind, text)]
    except (ValueError, KeyError, TypeError, AttributeError, ImportError):
        return None


def _es_imports(source: dict, node_id: str) -> list[dict]:
    """_imports for a file of an ES-module project. Its imports stand at the top of the module, so every test
    of the file has them all; one that loads only when its line runs (``import()``, ``require``) or loads
    nothing (a type) is conditional. A selector names a test or a suite of the file."""
    record, tests = source["record"], source["tests"]
    if not record["complete"]:
        raise ValueError("Test source does not close what it opens: " + node_id.split("::", 1)[0])
    selector = node_id.split("::", 1)[1] if "::" in node_id else None
    if selector is not None and not any(
            name == selector or name.startswith(selector + " > ") or name.endswith(" > " + selector) for name in tests):
        raise ValueError("Declared test node is not statically defined in its source: " + node_id)
    return [{"module": item["specifier"], "lineno": item["line"],
             "conditional": item["type_only"] or item["form"] in ("dynamic", "require")}
            for item in record["imports"] if item["specifier"] is not None]


def _imports(tree: ast.Module, node_id: str) -> list[dict]:
    if isinstance(tree, dict) and "php" in tree:
        record = tree.get("record") or {}
        if tree["tests"] is None or not record.get("complete", True):
            raise ValueError("Test source does not parse as PHP: " + node_id.split("::", 1)[0])
        selector = node_id.split("::", 1)[1] if "::" in node_id else None
        if selector is not None and not any(
                name == selector or name.endswith("::" + selector) or name.startswith(selector + "::")
                for name in tree["tests"]):
            raise ValueError("Declared test node is not statically defined in its source: " + node_id)
        return [{"module": item["name"], "lineno": item["line"], "conditional": bool(item.get("conditional"))}
                for item in record.get("imports", [])]
    if isinstance(tree, dict) and "compiled" in tree:
        # A designed file of a compiled language has no imports to report (designed). A selector names one of
        # its cases, where the toolkit reads them from the text.
        selector = node_id.split("::", 1)[1] if "::" in node_id else None
        if selector is not None and tree["cases"] is not None and selector not in tree["cases"]:
            raise ValueError("Declared test node is not statically defined in its source: " + node_id)
        return []
    if isinstance(tree, dict):
        return _es_imports(tree, node_id)
    selector = [part.split("[", 1)[0] for part in node_id.split("::")[1:]]
    found = not selector
    imports = []
    local_classes = {}
    for statement in tree.body:
        if isinstance(statement, ast.ClassDef):
            # Repeated definitions and later assignments are not a reliable
            # local base declaration. Do not execute Python to disambiguate.
            local_classes[statement.name] = (
                statement if statement.name not in local_classes else None
            )
        elif isinstance(statement, (ast.Assign, ast.AnnAssign, ast.Import, ast.ImportFrom)):
            if isinstance(statement, ast.Assign):
                names = [target.id for target in statement.targets if isinstance(target, ast.Name)]
            elif isinstance(statement, ast.AnnAssign):
                names = [statement.target.id] if isinstance(statement.target, ast.Name) else []
            else:
                names = [alias.asname or alias.name.split(".")[0] for alias in statement.names]
            for name in names:
                if name in local_classes:
                    local_classes[name] = None

    linearizations = {}

    def lineage(cls, active=()):
        """C3 for local classes; foreign bases stay opaque lookup barriers."""
        if cls in active or len(active) >= 128:
            raise ValueError("Cyclic or excessively deep local test-class inheritance")
        if cls in linearizations:
            return linearizations[cls]
        bases = []
        for base in cls.bases:
            local = local_classes.get(base.id) if isinstance(base, ast.Name) else None
            bases.append(local or ("external", ast.dump(base, include_attributes=False)))
        sequences = [list(lineage(base, (*active, cls))) if isinstance(base, ast.ClassDef)
                     else [base] for base in bases] + [list(bases)]
        result = [cls]
        while any(sequences):
            sequences = [sequence for sequence in sequences if sequence]
            first = next((sequence[0] for sequence in sequences
                          if not any(sequence[0] in other[1:] for other in sequences)), None)
            if first is None:
                raise ValueError("Inconsistent local test-class inheritance")
            result.append(first)
            for sequence in sequences:
                if sequence[0] == first:
                    sequence.pop(0)
        linearizations[cls] = result
        return result

    def definition(classes, name):
        for cls in classes:
            if not isinstance(cls, ast.ClassDef):
                # An imported/unknown base may define or override this member.
                return None
            member = None
            bound = False
            for statement in cls.body:
                if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    if statement.name == name:
                        member, bound = statement, True
                elif isinstance(statement, (ast.Assign, ast.AnnAssign)):
                    targets = statement.targets if isinstance(statement, ast.Assign) else [statement.target]
                    if any(isinstance(target, ast.Name) and target.id == name for target in targets):
                        member, bound = None, True
            if bound:
                return member
        return None

    def visit_method(cls, method_name, conditional):
        nonlocal found
        classes = lineage(cls)
        method = definition(classes, method_name)
        if not isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return
        found = True
        # Class-body imports execute independently of which method supplies the
        # test. Constructors participate too, but sibling test bodies do not.
        for ancestor in classes:
            if isinstance(ancestor, ast.ClassDef):
                visit(ancestor.body, [], conditional)
        for name in ("__new__", "__init__", method_name):
            selected = definition(classes, name)
            if isinstance(selected, (ast.FunctionDef, ast.AsyncFunctionDef)):
                visit(selected.body, [], conditional, True)

    def visit_class(cls, conditional):
        classes = lineage(cls)
        names = set()
        for ancestor in classes:
            if isinstance(ancestor, ast.ClassDef):
                visit(ancestor.body, [], conditional)
                names.update(node.name for node in ancestor.body
                             if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)))
        for name in sorted(names):
            selected = definition(classes, name)
            if isinstance(selected, (ast.FunctionDef, ast.AsyncFunctionDef)):
                visit(selected.body, [], conditional, True)

    def visit(nodes, remaining, conditional=False, active=False):
        nonlocal found
        for node in nodes:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                if isinstance(node, ast.Import):
                    modules = [alias.name for alias in node.names]
                elif node.level:
                    modules = ["." * node.level + (node.module or "")]
                else:
                    modules = [node.module or ""] + [
                        (node.module + "." if node.module else "") + alias.name
                        for alias in node.names
                        if alias.name != "*"
                    ]
                for module in modules:
                    imports.append(
                        {"module": module, "lineno": node.lineno, "conditional": conditional}
                    )
            elif isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                if remaining:
                    if node.name == remaining[0]:
                        if isinstance(node, ast.ClassDef) and len(remaining) == 2:
                            visit_method(node, remaining[1], conditional)
                            continue
                        if len(remaining) == 1:
                            found = True
                            if isinstance(node, ast.ClassDef):
                                visit_class(node, conditional)
                                continue
                        visit(node.body, remaining[1:], conditional, len(remaining) == 1)
                elif not selector or active:
                    visit(node.body, [], conditional, active)
            else:
                for field in ("body", "orelse", "finalbody"):
                    body = getattr(node, field, None)
                    if isinstance(body, list):
                        visit(body, remaining, True, active)
                for handler in getattr(node, "handlers", []):
                    visit(handler.body, remaining, True, active)

    visit(tree.body, selector)
    if not found:
        raise ValueError("Declared test node is not statically defined in its source: " + node_id)
    return imports


def inspect_check_scope(path: str | Path, plan: dict, *, include_project_closure: bool = True) -> dict:
    """Inspect declared/inferred test nodes against frozen source ownership, read-only."""
    root = Path(path).expanduser().resolve(strict=True)
    kept = set(plan["selection"]["kept"])
    owners = {}
    for cap in plan["capabilities"]:
        for filename in cap["files"]:
            owners.setdefault(filename, set()).add(cap["id"])
    modules = _modules(root, plan)
    php_syms = None
    by_name = {c["name"]: c for c in plan["manifest"]["checks"]}
    results, issues, sources, source_bytes = [], [], {}, 0
    for check in by_name.values():
        evidence = {
            "name": check["name"],
            "test_nodes": [],
            "imports": [],
            "adapts": check.get("adapts"),
        }
        try:
            nodes = _nodes(check, root)
            evidence["test_nodes"] = nodes
            original = by_name.get(check.get("adapts"))
            if check.get("role") == "adapted" and (
                not nodes
                or original is None
                or original["name"] == check["name"]
                or original.get("role", "original") != "original"
            ):
                raise ValueError(
                    "Adapted checks need test_nodes and an adapts link to an original check frozen before edits"
                )
            if check.get("adapts") and check.get("role") != "adapted":
                raise ValueError("Only adapted checks can declare adapts")
            missing = set()
            for node in nodes:
                source = node_source(node)
                if source not in sources:
                    text = _read(root, source)
                    source_bytes += len(text.encode("utf-8"))
                    if source_bytes > 128 * 1024 * 1024:
                        raise ValueError("Test scope inspection exceeds the 128 MiB source limit")
                    sources[source] = parsed(text, source)
                tree = sources[source]
                for item in _imports(tree, node):
                    if isinstance(tree, dict) and "php" in tree:
                        if php_syms is None:
                            php_syms = _php_symbols(root, plan)
                        paths = sorted(php_syms.get(item["module"].lower(), set()))
                    elif isinstance(tree, dict):  # the file a relative specifier names among the plan's source
                        named = es_modules.resolve(item["module"], source, plan["inventory"])
                        paths = [named] if named else []
                    else:
                        paths = sorted(modules.get(item["module"], set()))
                    related = set().union(*(owners.get(p, set()) for p in paths))
                    retired = related - kept if related and related.isdisjoint(kept) else set()
                    evidence["imports"].append(
                        {
                            **item,
                            "test_node": node,
                            "source": source,
                            "paths": paths,
                            "capabilities": sorted(related),
                            "retired_capabilities": sorted(retired),
                        }
                    )
                    if not item["conditional"]:
                        missing.update(retired - set(check["capabilities"]))
            if missing:
                issues.append(
                    {
                        "code": "check_scope_mapping_incomplete",
                        "check": check["name"],
                        "detail": "Test imports exclusively retired source omitted from this check's capability mapping.",
                        "capabilities": sorted(missing),
                        "paths": sorted({node_source(n) for n in nodes}),
                    }
                )
            evidence["status"] = "inspected" if nodes else "not_inspected"
        except (OSError, UnicodeError, SyntaxError, ValueError, TypeError) as exc:
            evidence["status"] = "invalid"
            issues.append(
                {"code": "check_scope_invalid", "check": check["name"], "detail": str(exc)}
            )
        results.append(evidence)
    bc_report = None
    coupling_report = {"has_internal_coupling": False}
    if include_project_closure:
        from . import build_closure, scope_baseline, test_coupling
        if scope_baseline.applies(plan):
            bc_report = build_closure.inspect_build_closure(root, plan)
            if bc_report["missing_in_reduced_tree"]:
                issues.append(
                    {
                        "code": "missing_build_closure_files",
                        "detail": "Active build files reference intra-repository build descriptions omitted from the reduced scope tree.",
                        "paths": [item["path"] for item in bc_report["missing_in_reduced_tree"]],
                        "references": bc_report["missing_in_reduced_tree"],
                    }
                )
        coupling_report = test_coupling.inspect_test_internal_coupling(root, plan)
    return {
        "schema_version": 1,
        "operation": "check_scope_inspection",
        "status": "needs_review" if issues else "ready",
        "checks": results,
        "issues": issues,
        "limitations": list(LIMITATIONS),
        **({"build_closure": bc_report} if bc_report and (bc_report["missing_in_reduced_tree"] or bc_report["ambiguous_references"]) else {}),
        **({"test_internal_coupling": coupling_report} if coupling_report["has_internal_coupling"] else {}),
    }
