# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The manifest of a product job, generated from what a traced render used (product mode).

Nobody chooses a scope in product mode: the need set is what the render read, and the
units authors reduce are cut by the programs the render built and ran. ``survey`` looks at
a tree with the graph of its traced render (``product_trace.graph``): the need set, which
of it is text (a unit can own it), which is not (it is carried byte for byte) and which is
a symbolic link (neither), the tokens of the text, and the units. ``manifest`` writes that
down as a capability manifest: one required root, ``product``, and one capability a unit.
The units cover the wide need set, so that a job that has to go from the narrow set to the
wide one needs no new plan; each unit says which of its files only the wide set holds.
``units`` is the cut itself; ``duplicates`` finds files with the same bytes.

A unit is the files one program is made from and reads: a file of the tree is a program's
where it is among the sources of a built file the render started, or where a process that
was that program read it while it ran (and the helpers that process started). A script is
a program where a command was an interpreter given it (or the script itself), started no
program or script of the tree, and wrote something of the film and nothing a built program
is made of: what that command read is the script's. Files several programs use are a unit
of their own (``shared-N``) that the programs' units depend on. Everything else is
``driver``: what a launcher itself read, what a build command read that no program comes
from (a compiler's wrapper, another program's build script), a script that starts the
programs, what a command read whose code or module is an argument and no file. The graph
says who read what, command by command (a step's ``parts``); of a step that does not say
it nothing is a program's.
Without a graph there is one unit a top directory, and the top's own files are ``driver``.
"""
from __future__ import annotations

import ast
import hashlib
import os
from pathlib import Path
import re

import subprocess

from . import code_size, product_trace
from .repository import LIST_SECONDS, collect_snapshot, run_git

ROOT_ID, DRIVER = "product", "driver"
GOAL = "Render the declared film unchanged."
LABELS = {ROOT_ID: "the rendered product", DRIVER: "launcher and build files"}


def _slug(text, taken, prefix="unit-"):
    """An id for a unit named after a program: its file name, made of the characters an id may have."""
    stem = re.sub(r"[^A-Za-z0-9_.-]+", "-", os.path.splitext(os.path.basename(text))[0]).strip("-.") or "program"
    name, number = prefix + stem[:60], 1
    while name in taken:
        number += 1
        name = "%s%s-%d" % (prefix, stem[:60], number)
    taken.add(name)
    return name


def units(graph, need, tokens=None, narrow=None, limit=None, root=None):
    """The need set cut into units (see the module's text)::

        [{"id": "shared-1" | "unit-<program>" | "driver", "label": "...", "files": [...],
          "depends_on": [ids of the shared units its programs use], "programs": [...],
          "replay": [ids of the recorded steps that run its programs], "tokens": n,
          "wide": [its files that only the wide need set holds], "wide_tokens": n}]

    ``narrow``: the narrow need set, where ``need`` is the wide one (``product_trace.need``): a unit
    ``limit``: the tokens one author's scope holds. A unit over it is split (it needs ``tokens``):
    by the directories below the deepest directory its files share (the files that lie there stay
    the unit; a directory under ``PART_FLOOR`` tokens stays with it; a directory still over the
    limit is split again), and where directories do not bring it under the limit by files, in the
    order of their paths, a header with the source of its name (``<id>-part<n>``; a file over the
    limit is a part alone). A part keeps the unit's programs, replay and depends_on and names the
    unit under ``part_of``; a unit that depended on the unit depends on all its parts. With ``root``
    (the tree) the parts made by directories depend on each other as their files name each other
    (Python imports, quoted C and C++ includes, relative JavaScript and TypeScript imports; parts
    that name each other in a ring have no edge among them); parts cut by files have none.
    Each unit then names under ``wide`` the files a first candidate of the narrow set does not hold, and
    with ``tokens`` their tokens under ``wide_tokens`` (``files`` and ``tokens`` count the whole
    unit: what the narrow rung holds of it is the difference). Such a file was read by nothing;
    it is the unit's whose process listed its directory.

    ``need``: the files units may own (the need set's text). ``tokens``: a mapping from a file to
    its tokens (a number, or its entry of a measurement's inventory, which holds them), where a
    unit's size is wanted. ``programs`` names what a unit is the code of: a
    built file the render started, or a script it ran. The units stand in the order shared ones,
    programs, driver; every file of ``need`` is in exactly one.
    """
    need = sorted(set(need))
    if not graph:
        by_top = {}
        for name in need:
            by_top.setdefault(name.split("/", 1)[0] if "/" in name else None, []).append(name)
        taken, found = {DRIVER}, []
        for top in sorted(key for key in by_top if key is not None):
            found.append({"id": _slug(top, taken), "label": top, "files": by_top[top], "depends_on": [],
                          "programs": [], "replay": []})
        if None in by_top:
            found.append({"id": DRIVER, "label": LABELS[DRIVER], "files": by_top[None], "depends_on": [],
                          "programs": [], "replay": []})
        return _limited(_sized(found, tokens, narrow), tokens, narrow, limit, root)
    made, steps, wanted = graph.get("made", {}), graph.get("steps", ()), set(need)
    # 1. A built file the render started is a program; its sources are its unit's files.
    users, runs = {name: set() for name in need}, {}
    for step in steps:
        for program in step.get("started", ()):
            runs.setdefault(program, set()).add(step["id"])
    for program in graph.get("launcher", {}).get("started", ()):  # a command that is itself a built program
        if program in made:
            runs.setdefault(program, set())
    for program in sorted(runs):
        if program in made:
            for name in wanted.intersection(product_trace.sources(graph, program)):
                users[name].add(program)
    # 2. A file no built program comes from is whose process read it, part by part of each step (the graph
    # says who read what): a built program's, where a process that started that program read it; a
    # script's, where its interpreter's command read it, that command started no program or script of the
    # tree, and what it wrote is there but goes into no built program; the driver's in every other case
    # (a build command, a wrapper, a script that launches, the launcher itself), and where the graph
    # does not say. A file several of these read is shared by them.
    goes, queue = set(), [program for program in runs if program in made]
    while queue:  # every written file that goes into a program the render started
        name = queue.pop()
        if name not in goes and name in made:
            goes.add(name)
            queue.extend(made[name]["inputs"])
    loose = {name for name in need if not users[name]}
    launcher, listed = graph.get("launcher", {}), {}
    for name in set(launcher.get("reads", ())) | set(launcher.get("probed", ())) | set(launcher.get("started", ())):
        if name in loose:
            users[name].add(DRIVER)
    for directory in launcher.get("lists", ()):
        listed.setdefault(directory, set()).add(DRIVER)
    for step in steps:
        for part in step.get("parts", ()):  # (a step that does not say who read what: nothing of it is a program's)
            keys, launch = _owners(part, made, goes, wanted)
            for name in loose.intersection(part["reads"]):
                users[name].update([DRIVER] if name in launch else keys)
            for directory in part["lists"]:
                listed.setdefault(directory, set()).update(keys)
            for key in keys:
                if key != DRIVER:
                    runs.setdefault(key, set()).add(step["id"])
    # A file nothing read (the wide rung's) is whose process listed its directory.
    for name in loose:
        if not users[name]:
            users[name].update(listed.get(os.path.dirname(name) or ".", ()))
    groups = {}
    for name in need:
        groups.setdefault(frozenset(users[name]) or frozenset([DRIVER]), []).append(name)
    taken, found, shared, single = {DRIVER}, [], {}, {}
    for number, keys in enumerate(sorted((keys for keys in groups if len(keys) > 1), key=sorted), 1):
        programs = sorted(keys - {DRIVER})
        shared[keys] = {"id": "shared-%d" % number, "label": "shared by %d programs" % len(programs) if len(programs) > 1
                        else "shared with the launcher", "files": groups[keys], "depends_on": [], "programs": programs,
                        "replay": sorted(set().union(*(runs.get(program, set()) for program in programs)))}
        taken.add(shared[keys]["id"])
    alone = sorted(next(iter(keys)) for keys in groups if len(keys) == 1 and DRIVER not in keys)
    stems = [os.path.splitext(os.path.basename(program))[0] for program in alone]
    for program in alone:
        keys = frozenset([program])
        # Programs of one name in several directories (film/tree/render, film/tram/render) are told apart by
        # their directory: tree-render, tram-render.
        named = program if stems.count(os.path.splitext(os.path.basename(program))[0]) == 1 else \
            os.path.basename(os.path.dirname(program)) + "-" + os.path.basename(program)
        single[program] = {"id": _slug(named, taken), "label": program, "files": groups[keys],
                           "depends_on": sorted(unit["id"] for other, unit in shared.items() if program in other),
                           "programs": [program], "replay": sorted(runs.get(program, ()))}
    # A program that has no file of its own but shares all of them is still named by the shared units.
    found = [shared[keys] for keys in sorted(shared, key=lambda keys: int(shared[keys]["id"].split("-")[1]))]
    found += [single[program] for program in sorted(single)]
    if frozenset([DRIVER]) in groups:
        found.append({"id": DRIVER, "label": LABELS[DRIVER], "files": groups[frozenset([DRIVER])],
                      "depends_on": sorted(unit["id"] for keys, unit in shared.items() if DRIVER in keys),
                      "programs": [], "replay": []})
    return _limited(_sized(found, tokens, narrow), tokens, narrow, limit, root)


def _owners(part, made, goes, wanted):
    """Whose the files are that a part of a step read: (the keys, the part's own names that only launch)."""
    programs = part.get("programs", ())
    built = [program for program in programs if program in made]
    scripts = [program for program in programs if program not in made]
    if part.get("script") is not None and part["script"] not in scripts:
        scripts.append(part["script"])
    if built:  # the process became a built program: the script that started it launches
        return built, scripts
    if len(scripts) == 1 and scripts[0] in wanted and not part.get("starts") and part.get("made") \
            and not goes.intersection(part["made"]):
        return scripts, ()
    return [DRIVER], ()


def _sized(found, tokens, narrow=None):
    for unit in found:
        if tokens is not None:
            unit["tokens"] = sum(_count(tokens.get(name)) for name in unit["files"])
        if narrow is not None:
            unit["wide"] = [name for name in unit["files"] if name not in narrow]
            if tokens is not None:  # of its tokens, those of the files only the wide rung holds
                unit["wide_tokens"] = sum(_count(tokens.get(name)) for name in unit["wide"])
    return found


PART_FLOOR = 2000  # a directory smaller than this stays with the unit above it
_SCRIPTS = (".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx")
_SCRIPT_IMPORT = re.compile(rb"""(?:\bfrom|\bimport|\brequire\s*\()\s*['"](\.{1,2}/[^'"\n]+)['"]""")


def _limited(found, tokens, narrow, limit, root):
    """The units with every one that is over ``limit`` split into parts (see ``units``)."""
    if not limit or tokens is None:
        return found
    taken, result, parts_of = {unit["id"] for unit in found}, [], {}
    for unit in found:
        if unit["tokens"] <= limit:
            result.append(unit)
            continue
        cut, pieces, groups = [], [], _by_directory(unit["files"], tokens, limit)
        for names, files in groups:
            ident = unit["id"] if not names else _slug("-".join(names), taken, unit["id"] + "-")
            label = unit["label"] if not names else os.path.join(os.path.commonpath(
                [os.path.dirname(name) or "." for name in unit["files"]]), *names).lstrip("./") or names[-1]
            packed = _by_files(files, tokens, limit)
            if len(packed) == 1:
                pieces.append((ident, label, files, ident))
            else:  # directories did not bring it under the limit: by files, each part numbered
                taken.discard(ident)
                for number, some in enumerate(packed, 1):
                    pieces.append((_slug("part%d" % number, taken, ident + "-"), "%s, part %d" % (label, number), some, ident))
        if len(pieces) == 1:  # nothing to cut it by (one file, or one name of files): the unit as it is
            result.append(unit)
            continue
        edges = _edges(root, pieces) if root is not None and len(groups) > 1 else {}
        for ident, label, files, group in pieces:
            cut.append(dict(unit, id=ident, label=label, files=files, part_of=unit["id"],
                            depends_on=sorted(set(unit["depends_on"]) | set(edges.get(group, ())) - {ident})))
            taken.add(ident)
        for part in cut:  # an edge to a directory that was cut by files is an edge to each of its parts
            part["depends_on"] = sorted(_union_ids(part["depends_on"], pieces, part["id"]))
        parts_of[unit["id"]] = [part["id"] for part in cut]
        result.extend(_sized(cut, tokens, narrow))
    for unit in result:  # what depended on a unit depends on all its parts
        if unit.get("part_of") is None or unit["part_of"] not in parts_of:
            unit["depends_on"] = sorted({part for name in unit["depends_on"] for part in parts_of.get(name, [name])})
        else:
            unit["depends_on"] = sorted({part for name in unit["depends_on"]
                                         for part in (parts_of.get(name, [name]) if name != unit["part_of"] else [name])
                                         if part != unit["id"]} - ({unit["part_of"]} - set(parts_of[unit["part_of"]])))
    return result


def _union_ids(names, pieces, own):
    """The ids ``names`` with a group's name replaced by the ids of its parts."""
    by_group = {}
    for ident, _, _, group in pieces:
        by_group.setdefault(group, []).append(ident)
    return {ident for name in names for ident in by_group.get(name, [name]) if ident != own}


def _by_directory(files, tokens, limit):
    """[(the directories below the files' common one, files)]: the files that lie in the common
    directory (with the directories that are too small to stand alone) first, under no name."""
    total = lambda names: sum(_count(tokens.get(name)) for name in names)  # noqa: E731
    common = os.path.commonpath([os.path.dirname(name) or "." for name in files])
    own, below = [], {}
    for name in files:
        rest = os.path.relpath(name, common).split(os.sep)
        if len(rest) == 1:
            own.append(name)
        else:
            below.setdefault(rest[0], []).append(name)
    if not below or (len(below) == 1 and not own and total(files) <= limit):
        return [((), sorted(files))]
    parts = []
    for name in sorted(below):
        if total(below[name]) < PART_FLOOR:
            own.extend(below[name])
        elif total(below[name]) > limit:
            parts.extend(((name,) + more, some) for more, some in _by_directory(below[name], tokens, limit))
        else:
            parts.append(((name,), sorted(below[name])))
    return ([((), sorted(own))] if own else []) + parts


def _by_files(files, tokens, limit):
    """Files packed in the order of their paths into parts of at most ``limit`` tokens; files of
    one directory and one name (a header and its source) stay together; what is over the limit by
    itself is a part alone."""
    stems = {}
    for name in sorted(files):
        stems.setdefault(os.path.splitext(name)[0], []).append(name)
    parts, size = [[]], 0
    for stem in sorted(stems):
        weight = sum(_count(tokens.get(name)) for name in stems[stem])
        if parts[-1] and size + weight > limit:
            parts.append([])
            size = 0
        parts[-1].extend(stems[stem])
        size += weight
    return parts


def _edges(root, pieces):
    """{group: the groups its files name}, without the edges among groups that name each other in a ring."""
    group_of = {name: group for _, _, files, group in pieces for name in files}
    names = {}
    for name, group in group_of.items():
        for other in _references(Path(root), name, group_of):
            if group_of[other] != group:
                names.setdefault(group, set()).add(group_of[other])
    ring = {group: ring_number for ring_number, members in enumerate(
        product_trace._rings({group: sorted(found) for group, found in names.items()})) for group in members}
    return {group: {other for other in found if ring.get(other, -1) != ring.get(group, -2)}
            for group, found in names.items()}


def _references(root, name, known):
    """The files among ``known`` that the file ``name`` of the tree ``root`` names: what a Python
    file imports, a C or C++ file includes by a quoted name, a JavaScript or TypeScript file
    imports by a relative path. Nothing for any other file or for one that cannot be read."""
    try:
        data = (root / name).read_bytes()
    except OSError:
        return set()
    here, found = os.path.dirname(name), set()

    def first(candidates):
        for candidate in candidates:
            candidate = os.path.normpath(candidate)
            if candidate in known and candidate != name:
                found.add(candidate)
                return True
        return False
    if name.endswith(".py"):
        try:
            parsed = ast.parse(data)
        except (SyntaxError, ValueError):
            return set()
        for node in ast.walk(parsed):
            modules = []
            if isinstance(node, ast.Import):
                modules = [(alias.name, 0) for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                modules = [(node.module or "", node.level)] + [
                    (((node.module + ".") if node.module else "") + alias.name, node.level) for alias in node.names]
            for module, level in modules:
                path = module.replace(".", "/")
                if level:  # relative: from the package the file is in, one directory up a further dot
                    bases = [os.path.normpath(os.path.join(here, *([".."] * (level - 1))))]
                else:      # absolute: from the tree's top, or from a directory above the file
                    bases, at = ["."], here
                    while at:
                        bases.append(at)
                        at = os.path.dirname(at)
                first(os.path.join(base, path + ending) for base in bases for ending in (".py", "/__init__.py"))
    elif name.endswith(INCLUDED):
        for word in _QUOTED.findall(data):
            word = os.fsdecode(word)
            beside = os.path.join(here, word)
            if not first([beside]):
                ending = [other for other in known if other.endswith("/" + word) or other == word]
                if len(ending) == 1 and ending[0] != name:
                    found.add(ending[0])
    elif name.endswith(_SCRIPTS):
        for word in _SCRIPT_IMPORT.findall(data):
            base = os.path.join(here, os.fsdecode(word))
            first([base] + [base + ending for ending in _SCRIPTS] + [os.path.join(base, "index" + ending) for ending in _SCRIPTS])
    return found


def _count(entry):
    """A file's tokens: the number itself, or the ``tokens`` of its entry in a measurement's inventory."""
    if isinstance(entry, dict):
        entry = entry.get("tokens")
    return int(entry or 0)


def _tracked(root):
    """The files Git holds of the tree ``root``, or None where the tree is no Git work tree of its own
    (a plain folder, which is reviewed as it lies there)."""
    try:
        top = run_git(root, "rev-parse", "--show-toplevel", timeout=LIST_SECONDS)
        if top.returncode or os.path.realpath(os.fsdecode(top.stdout).strip()) != str(root):
            return None
        listed = run_git(root, "ls-files", "-z", "--cached", timeout=LIST_SECONDS)
    except (OSError, subprocess.SubprocessError):
        return None
    return None if listed.returncode else {os.fsdecode(name) for name in listed.stdout.split(b"\0") if name}


def survey(root, graph=None, limit=None):
    """What a product manifest of the tree ``root`` (the original, as it is reviewed) holds::

        {"need": [...],      # the narrow need set (product_trace.need): every file without a graph
         "need_wide": [...], # the wide one: also the entries of the directories the render listed
         "text": [...],      # the wide set's files a unit can own: text, measured
         "carry": [...],     # those that are no text: carried byte for byte
         "links": [...],     # symbolic links among them: a unit cannot own one and none can be carried
         "left_out": [...],  # the repository's other files: not in the edition
         "unlisted": [...],  # files Git holds that the render used and no manifest can name (below build/,
                             # vendor/ and the other directories no snapshot lists): not in the edition either
         "tokens": {file: n}, "units": [...]}

    ``limit``: the tokens one author's scope holds; a unit over it is split (``units``).
    A file is the repository's where Git holds it: a file that only lies in the tree (untracked) is in
    no export of the reviewed commit, so it is in no list here. A plain folder's files are all its own.
    """
    from .iteration import ITERATION_MARKER, is_valid_marker_file
    root = Path(root).resolve(strict=True)
    snapshot = collect_snapshot(root)
    valid_marker = (
        ITERATION_MARKER in snapshot["files"]
        and is_valid_marker_file(root / ITERATION_MARKER, snapshot["files"][ITERATION_MARKER])
    )
    raw_held = _tracked(root)
    held = None if raw_held is None else (raw_held - ({ITERATION_MARKER} if valid_marker else set()))
    files = {
        name: entry
        for name, entry in snapshot["files"].items()
        if (held is None or name in held) and not (valid_marker and name == ITERATION_MARKER)
    }
    wide = product_trace.need(graph, files) if graph else sorted(files)
    need = product_trace.need(graph, files, listings=False) if graph else wide
    used = product_trace.need(graph, held) if graph and held is not None else held or ()
    links = [name for name in wide if "symlink_target" in files[name]]
    plain = [name for name in wide if name not in set(links)]
    measured = code_size.measure_code_size(root, snapshot=snapshot, owned=plain)["inventory"]
    text = [name for name in plain if name in measured]
    tokens = {name: measured[name]["tokens"] for name in text}
    return {"need": need, "need_wide": wide, "text": text, "carry": [name for name in plain if name not in measured],
            "links": links, "left_out": sorted(set(files) - set(wide)),
            "unlisted": sorted(set(used) - set(snapshot["files"])), "tokens": tokens,
            "units": units(graph, text, tokens, set(need), limit, root)}


def manifest(root, product, graph=None, name=None, found=None, limit=None):
    """The capability manifest of a product job for the tree ``root``: the root ``product`` (required,
    no files of its own), one capability a unit with its files as ``paths``, no checks, the block
    ``product`` as it was given, and under ``carry`` the need set's files that are no text.
    ``found``: a ``survey`` of the same tree and graph, where the caller has one.
    """
    found = survey(root, graph, limit) if found is None else found
    capabilities = [{"id": ROOT_ID, "label": LABELS[ROOT_ID], "parent": None, "required": True,
                     "description": "", "paths": [], "depends_on": []}]
    for unit in found["units"]:
        capabilities.append({"id": unit["id"], "label": unit["label"], "parent": ROOT_ID, "required": False,
                             "description": ", ".join(unit["programs"]), "paths": list(unit["files"]),
                             "depends_on": list(unit["depends_on"])})
    return {"schema_version": 1, "name": str(name or Path(root).resolve().name or ROOT_ID), "goal": GOAL,
            "capabilities": capabilities, "checks": [], "product": product, "carry": list(found["carry"])}


def duplicates(root, files):
    """The groups of files with the same bytes among ``files`` of the tree ``root``: [[paths], ...],
    each group sorted, the groups in the order of their first path. An empty file is like no other;
    a name that is no ordinary file (a link, a directory, nothing) is in no group."""
    root, by_size = Path(root), {}
    for name in sorted(set(files)):
        path = root / name
        if path.is_file() and not path.is_symlink() and path.stat().st_size:
            by_size.setdefault(path.stat().st_size, []).append(name)
    by_digest = {}
    for names in by_size.values():
        if len(names) < 2:
            continue
        for name in names:
            digest = hashlib.sha256()
            with (root / name).open("rb") as stream:
                for block in iter(lambda: stream.read(1 << 20), b""):
                    digest.update(block)
            by_digest.setdefault(digest.hexdigest(), []).append(name)
    return sorted(sorted(names) for names in by_digest.values() if len(names) > 1)


# What the C preprocessor reads: a copy of such a file can be one line that includes another copy.
INCLUDED = (".h", ".hh", ".hpp", ".hxx", ".inc", ".ipp", ".tpp", ".c", ".cc", ".cpp", ".cxx", ".m", ".mm")
_QUOTED = re.compile(rb'^[ \t]*#[ \t]*(?:include|import)[ \t]*"([^"\n]+)"', re.M)
# What makes a file's text depend on where it lies or on how it was reached: no copy that holds one, or that
# reaches a file that holds one, is merged.
_PLACED = re.compile(rb'__FILE__|__BASE_FILE__|__INCLUDE_LEVEL__'
                     rb'|^[ \t]*#[ \t]*(?:include|import)[ \t]*[^"<\s]', re.M)  # (also #include_next)
_COMMENTS = re.compile(rb"/\*.*?\*/|//[^\n]*", re.S)
# A compiler by its file name (also with a target before it and a version after it): the only programs that
# may have read a copy that is merged.
_COMPILER = re.compile(r"(?:[\w.+]+-)*(?:g?cc|[gc]\+\+|clang(?:\+\+)?|cpp|cc1(?:plus|obj|objplus)?|tcc|ic[cx]|icpc|icpx)"
                       r"(?:-[\d.]+)?$")


def merges(root, graph, files):
    """The copies among ``files`` of the tree ``root`` that can be merged without a model: a file
    with the same bytes as another, made one line that includes the other::

        [{"keep": "src/a/vec.h", "replace": "src/b/vec.h", "text": '#include "../a/vec.h"\n', "steps": [3]}]

    (``steps``: the recorded steps that read the copy.) A copy is named only where nothing the
    graph and the files say stands against the merge:

    - it is a file the C preprocessor reads, by its name, and it is more than comments (a notice
      that every folder carries stays a notice);
    - every program whose process read it is a compiler by its name (``graph["readers"]``): the
      launcher's shell, a program of the tree and a generator that reads a header as data are
      none, and a graph that does not say the readers names no copy; and every step that read it
      or checked for it made something that goes into a program the render started, and the
      launcher itself neither read nor checked for it (a program that asks for a header's size
      would be told another);
    - every file its includes reach, to any depth, has the same bytes from the copy's directory
      as from the kept copy's, or is there from neither (an include is looked for beside the file
      that names it; ``#import`` is read as an include);
    - neither the copy nor any file it reaches holds ``__FILE__``, ``__BASE_FILE__``,
      ``__INCLUDE_LEVEL__``, ``#include_next`` or an include that is no plain name in quotes or
      angle brackets: these tell where a file lies, and a merged copy lies elsewhere.

    Of a group the copy that most steps read is kept, the first by path among equals; one that
    cannot be replaced is kept before any other. That the film stays the same is not shown here:
    whoever applies the merge compares the product as after any change. ``tied`` says which units
    a merge makes depend on each other.
    """
    root, made, steps = Path(root), graph.get("made", {}), graph.get("steps", ())
    told, readers, launcher = graph.get("readers"), {}, graph.get("launcher", {})
    own = set(launcher.get("reads", ())) | set(launcher.get("probed", ())) | set(launcher.get("started", ()))
    for step in steps:
        for name in list(step.get("reads", ())) + list(step.get("probed", ())):
            readers.setdefault(name, set()).add(step["id"])
    goes, queue = set(), [name for step in steps for name in step.get("started", ()) if name in made]
    while queue:  # every written file that goes into a program the render started
        name = queue.pop()
        if name not in goes and name in made:
            goes.add(name)
            queue.extend(made[name]["inputs"])
    builds = {made[name]["step"] for name in goes} - {None}
    texts = {}

    def text_of(name):
        if name not in texts:
            path = root / name
            texts[name] = path.read_bytes() if path.is_file() else None if not path.exists() else False
        return texts[name]

    def alike(first, second, seen):
        """Whether the file ``first`` and all it reaches is, byte for byte, what ``second`` and all it reaches
        is, with nothing in any of them that tells where it lies."""
        if (first, second) in seen:
            return True
        seen.add((first, second))
        one, two = text_of(first), text_of(second)
        if one is None or two is None:
            return one is None and two is None  # there from neither: the compiler looks elsewhere for both
        if one is False or one != two or _PLACED.search(one):
            return False
        here, there = os.path.dirname(first), os.path.dirname(second)
        return all(alike(os.path.normpath(os.path.join(here, word)), os.path.normpath(os.path.join(there, word)), seen)
                   for word in map(os.fsdecode, _QUOTED.findall(one)))
    found = []
    for group in duplicates(root, files):
        fits = {name: name.endswith(INCLUDED) and name not in own and bool(readers.get(name))
                and readers[name] <= builds and '"' not in name and "\n" not in name
                and told is not None and bool(told.get(name)) and all(_COMPILER.match(program) for program in told[name])
                and bool(_COMMENTS.sub(b"", text_of(name) or b"").strip()) for name in group}
        keep = min(group, key=lambda name: (fits[name], -len(readers.get(name, ())), name))
        for name in group:
            if name != keep and fits[name] and alike(name, keep, set()):
                found.append({"keep": keep, "replace": name, "steps": sorted(readers[name]),
                              "text": '#include "%s"\n' % os.path.relpath(keep, os.path.dirname(name) or ".").replace(os.sep, "/")})
    return sorted(found, key=lambda merge: merge["replace"])


def tied(units, merges):
    """What the merges mean for the units: ``(units, merges)``.

    A merged copy is one line that includes the kept copy, so the unit that owns the copy needs
    the kept copy's unit: it gets that unit under ``depends_on`` (the units given are not
    changed), and the kept copy's author is done before the copy's unit is worked on. A merge
    that would make units depend on each other in a ring is left out of the merges answered, as
    is one of a file that no unit owns; a merge inside one unit changes no unit.
    """
    units = [dict(unit, depends_on=list(unit["depends_on"])) for unit in units]
    owner = {name: unit for unit in units for name in unit["files"]}
    needs = {unit["id"]: unit["depends_on"] for unit in units}

    def reaches(start, goal):
        seen, queue = set(), [start]
        while queue:
            ident = queue.pop()
            if ident == goal:
                return True
            if ident not in seen:
                seen.add(ident)
                queue.extend(needs.get(ident, ()))
        return False
    kept = []
    for merge in merges:
        copy, other = owner.get(merge["replace"]), owner.get(merge["keep"])
        if copy is None or other is None:
            continue
        if copy is not other and other["id"] not in copy["depends_on"]:
            if reaches(other["id"], copy["id"]):
                continue
            copy["depends_on"].append(other["id"])
            copy["depends_on"].sort()
        kept.append(merge)
    return units, kept


def merged(tree, merges):
    """Write the merges into the tree ``tree`` (a candidate's files): each copy that still has the
    bytes of the copy it is merged into becomes its one line. The paths that were changed, sorted;
    a copy that is no ordinary file of the tree, or no longer the same as the kept one, is left."""
    tree, changed = Path(tree).resolve(), []
    for merge in merges:
        copy, kept = tree / merge["replace"], tree / merge["keep"]
        if copy.is_symlink() or not copy.is_file() or not kept.is_file() or not copy.resolve().is_relative_to(tree) \
                or copy.read_bytes() != kept.read_bytes():
            continue
        copy.write_text(merge["text"], encoding="utf-8")
        changed.append(merge["replace"])
    return sorted(changed)
