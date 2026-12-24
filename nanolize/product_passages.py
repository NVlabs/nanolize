# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The passages that the units of a product job repeat, and the groups of files that share them.

A film made of several scene programs holds passages that were copied from one program into the
next. A product job cuts the code into units, one author session a unit, and an author changes its
own unit's files alone: a passage that stands in two units is no author's to make one. So a step
of its own finds what the units repeat, groups the files that share it, and gives each group to
one author, who moves the repetition into one new file that the group's units then share. Here is
the part of that step that needs no model and knows no job: ``find`` reads the files and marks the
lines that are repeated, ``measure`` says how much that is, and ``groups`` cuts the files into the
groups one author each can face, with the unit that hosts a group's new file and the path it gets.

What is repeated is decided on the files' lines as text, and no language is parsed (``lines``): a
line's outer white space is cut, its inner white space made one space, and blank lines are left
out, so two copies that are indented differently, or of which one has a blank line more, are the
same lines (only where a file's indentation is its meaning, as in Python, does it stay part of the
line). Comments do not count, as far as a file's name says how they are written, and where it says
nothing, no line that starts with a usual comment mark: a notice that every file carries would be
a passage that joins all files of a project into one group. A passage is MIN_LINES such lines in
a row, or more, that stand in the files of two or more units and hold at least MIN_CHARACTERS
characters outside white space: what one unit repeats inside itself is its own author's to fold,
and six lines of closing braces stand in every file. And a group of files is given to an author
only where one copy of its passages would save MIN_SAVES characters or more: a dozen repeated
lines are not worth a call.

Every figure is in characters outside white space of the lines so read. ``repeated`` is what the
passages hold, every copy counted. ``saves`` is what keeping one copy of every repeated line would
take away: an upper bound, because the new file, the lines that name it and whatever differs
between two copies beside their lines cost some of it back.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import subprocess

from . import product_drafts, product_manifest
from .repository import LIST_SECONDS, run_git

MIN_LINES = 6               # a passage is at least this many lines in a row, as ``lines`` reads them
MIN_CHARACTERS = 120        # and holds at least this many characters outside white space
MIN_SAVES = 400             # a group saves at least this many characters: less is not worth an author's call
CAP = 120_000               # the characters of repeated passages a group holds at most (a pair of files may hold more)
MAX_FILE = 2 * 1024 * 1024  # a file of more bytes is not read
MAX_TOLD = 400              # the passages a group lists at most; how many more it has stands under "passages_more"
# The C family: what the C preprocessor reads (product_manifest.INCLUDED) and what is written like it. Its suffixes,
# and those of every list below, are compared in lower case: "x.C" and "x.H" are of the family.
C_FAMILY = product_manifest.INCLUDED + (".c++", ".h++", ".inl", ".cu", ".cuh")
# Those of the family that no build compiles on their own: a file is one only where another includes it.
HEADERS = (".h", ".hh", ".hpp", ".hxx", ".h++", ".inc", ".inl", ".ipp", ".tpp", ".cuh")
# How a file writes its comments, by its suffix or by its name (``lines``): between ``/*`` and ``*/`` and behind
# ``//`` (the family, what is written near it, and the shaders), or behind one mark at the start of a line.
C_LIKE = C_FAMILY + (".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".java", ".go", ".rs", ".cs", ".swift", ".kt", ".kts",
                     ".scala", ".dart", ".php", ".hx", ".css", ".scss", ".less", ".proto", ".glsl", ".vert", ".frag",
                     ".geom", ".comp", ".tesc", ".tese", ".vsh", ".fsh", ".hlsl", ".hlsli", ".fx", ".cginc", ".shader",
                     ".wgsl", ".metal", ".cl")
HASH_LINES = (".py", ".pyx", ".pxd", ".pyi", ".sh", ".bash", ".zsh", ".ksh", ".fish", ".awk", ".rb", ".pl", ".pm", ".r",
              ".jl", ".tcl", ".nim", ".ex", ".exs", ".yaml", ".yml", ".toml", ".cfg", ".conf", ".properties", ".cmake",
              ".mk", ".ninja", ".bzl", ".gn", ".gni")
HASH_NAMES = ("Makefile", "makefile", "GNUmakefile", "CMakeLists.txt")
DASH_LINES = (".lua", ".sql", ".hs", ".elm", ".adb", ".ads", ".vhd", ".vhdl")
SEMICOLON_LINES = (".asm", ".s", ".ini", ".lisp", ".lsp", ".el", ".scm", ".clj", ".cljs")
PERCENT_LINES = (".tex", ".sty", ".cls", ".erl", ".hrl")
COMMENT_STARTS = {"#": HASH_LINES, "--": DASH_LINES, ";": SEMICOLON_LINES, "%": PERCENT_LINES}
# What a comment's line starts with in a file whose name says nothing of its comments; and a hash that stands alone.
USUAL_STARTS = ("//", "/*", "*", "--", ";", "%", "#!")
# The files in which the white space a line starts with is meaning: there it is part of the line.
INDENTED = (".py", ".pyx", ".pxd", ".pyi", ".yaml", ".yml", ".mk")
INDENTED_NAMES = ("Makefile", "makefile", "GNUmakefile")

_OPENS = re.compile(r"""/[/*]|["'`]""")  # where a comment or a literal of a C-like file may start
# A literal that ends on its line: from a quote to the next of its kind that no backslash stands before.
_LITERALS = {quote: re.compile(r"%s[^%s\\\n]*(?:\\[^\n][^%s\\\n]*)*%s" % (4 * (quote,))) for quote in "\"'`"}


def _uncommented(text):
    """The text of a C-like file without its comments: ``/* ... */`` and ``// ...`` to the end of
    its line, each replaced by the line breaks it holds and nothing else, so that every line
    keeps its number. A string or character literal that ends on its line (between two quotes of
    one kind, ``"``, ``'`` or a backtick, a backslash taking the character behind it along) is
    passed over as it is written: ``//`` and ``/*`` inside one start no comment. A quote that
    nothing closes on its line is a character like any other (an apostrophe in a ``#error``, the
    name of a lifetime). Outside literals this is what product_manifest._COMMENTS takes.

    One pass over the text: a ``/*`` that nothing closes is looked at once, and those behind it
    are not read to the end again; nor is a line read again for every quote of a kind that did
    not close on it (what follows a later one is the end of what followed the first)."""
    parts, taken, at, closes, open_to = [], 0, 0, True, dict.fromkeys(_LITERALS, 0)
    while True:
        found = _OPENS.search(text, at)
        if found is None:
            return "".join(parts) + text[taken:]
        at, mark, end = found.start(), found.group(), -1
        if mark == "//":
            end = text.find("\n", at)
            end = len(text) if end < 0 else end
        elif mark == "/*":
            if closes:
                end = text.find("*/", at + 2)
                closes = end >= 0
                end = end + 2 if closes else -1
        elif at >= open_to[mark]:
            literal = _LITERALS[mark].match(text, at)
            if literal is not None:
                at = literal.end()
                continue
            end_of_line = text.find("\n", at)
            open_to[mark] = len(text) if end_of_line < 0 else end_of_line
        if end < 0:
            at += 1
        else:
            parts += [text[taken:at], "\n" * text.count("\n", at, end)]
            taken = at = end


def lines(data, name=None):
    """The lines of a file with the bytes ``data`` as passages are compared: ``[(number, text)]``,
    the number counted from 1 in the file as it is written. The bytes are read as UTF-8 (what is
    none becomes the replacement character; a byte order mark at the start is no part of the
    first line) and split at "\\n". Of each line the white space around it is cut and every run of
    white space inside it is one space, so that a copy with another indentation is the same lines;
    a line that holds nothing else is left out, so that a blank line inside one copy does not end
    the passage.

    ``name``, the file's path, says how the file writes its comments, which do not count, and
    whether its indentation is meaning. Its suffix is compared in lower case:

    - a C-like file (C_LIKE): ``/* ... */``, over as many lines as it has, and ``// ...`` to the
      end of its line are taken out before anything else, each line keeping its number; a line
      that was only comment is then blank, and a comment behind code is not of the line's text.
      Lexical (``_uncommented``): what stands inside a string that ends on its line is no comment.
    - a file whose comments start with one mark (COMMENT_STARTS: a hash, two dashes, a semicolon
      or a per cent sign; HASH_NAMES: a hash): a line whose first characters outside white space
      are that mark is left out. Nothing is cut behind code: the mark can stand in a string.
    - any other name: a line is left out that starts with a mark comments usually start with
      (USUAL_STARTS, and a hash with white space or nothing behind it; ``#include`` is code). The
      file's language is not known, so this is a guess that errs towards reading less: a notice
      at the head of every file must be no passage.
    - no name: nothing is taken out.

    So two lines of code with a line of comment between them follow each other. That decides only
    what counts as repeated, never what a file means.

    In a file whose indentation is meaning (INDENTED, INDENTED_NAMES) the white space a line starts
    with stays before its text as it is written: there two lines that differ in nothing else are
    not the same line."""
    text = data.decode("utf-8", errors="replace")
    text = text[1:] if text.startswith("\ufeff") else text
    starts, alone, indented = (), False, False
    if name is not None:
        path = PurePosixPath(name)
        suffix = path.suffix.lower()
        indented = suffix in INDENTED or path.name in INDENTED_NAMES
        if suffix in C_LIKE:
            text = _uncommented(text)
        elif path.name in HASH_NAMES:
            starts = ("#",)
        else:
            starts = next(((mark,) for mark, suffixes in COMMENT_STARTS.items() if suffix in suffixes), USUAL_STARTS)
            alone = starts is USUAL_STARTS
    found = []
    for number, line in enumerate(text.split("\n"), 1):
        words = line.split()
        if not words or alone and words[0] == "#":
            continue
        read = " ".join(words)
        if not read.startswith(starts):
            found.append((number, line[:len(line) - len(line.lstrip())] + read if indented else read))
    return found


def _runs(marks):
    """The runs of marked lines among ``marks`` (a bytearray, one byte a line: 1 where it is marked):
    ``[(first, end)]``, each as long as it can be, ``end`` the line behind the run's last."""
    found, first = [], marks.find(1)
    while first >= 0:
        end = marks.find(0, first)
        end = len(marks) if end < 0 else end
        found.append((first, end))
        first = marks.find(1, end)
    return found


def _settle(order, marks, sizes, again, drop):
    """Drops the runs of marked lines that are no passage, until none is left. ``order``: the files;
    ``marks`` and ``sizes``: under each file its marks (``_runs``) and the characters of its lines.
    A run is no passage with fewer than MIN_LINES lines or MIN_CHARACTERS characters, and
    ``drop(file, first, end)`` then unmarks what of it counts no longer, there and in other files
    (a copy whose other copy went). Whatever it unmarks, it names in ``again``: (file, line) of
    the lines on both sides of the lines that went.

    Every run is looked at once, and after that only the runs around the lines that ``again``
    names, each no further than a passage needs (every line that is read holds a character, so
    a run of MIN_CHARACTERS lines holds as many). The work so grows with the lines that are
    unmarked and not with the rounds: unmarking a line can leave another run short, that one the
    next, and so on through a whole tree. Marks only go, and a run that is short stays short
    whatever else goes, so the order in which the runs are looked at changes nothing of what is
    left."""
    for at in order:
        for first, end in _runs(marks[at]):
            if end - first < MIN_LINES or sum(sizes[at][first:end]) < MIN_CHARACTERS:
                drop(at, first, end)
    reach = max(MIN_LINES, MIN_CHARACTERS)
    while again:
        at, line = again.pop()
        mine = marks[at]
        if 0 <= line < len(mine) and mine[line]:
            low = max(0, line - reach)
            first = mine.rfind(0, low, line) + 1 or low
            end = mine.find(0, line, line + reach)
            end = min(len(mine), line + reach) if end < 0 else end
            if end - first < reach and (end - first < MIN_LINES or sum(sizes[at][first:end]) < MIN_CHARACTERS):
                drop(at, first, end)


def find(root, units, kept=()):
    """What the units' files repeat across units: the value that ``measure`` and ``groups`` take.

    ``root``: the tree. ``units``: {unit: the paths it owns, relative to ``root``}. ``kept``: paths
    that are never read (those a job keeps as the original's). Of a unit's paths those are read
    that are ordinary files (no link), not empty, of at most MAX_FILE bytes and text
    (product_drafts.is_text); a path that two units name counts for the first of them in the
    order of their ids.

    1. Every MIN_LINES lines in a row of a file (``lines``, read by the file's name: without its
       comments) are a window, and a window has a key: the digest of its lines.
    2. A key is repeated when windows with it stand in the files of two or more units. The lines
       of those windows are marked.
    3. The marked lines that follow each other in a file are a run. A run that holds fewer than
       MIN_CHARACTERS characters is dropped: its lines are unmarked and its windows count no
       longer, for their keys either, so a key can stop being repeated and unmark lines of other
       files. 2 and 3 are done again until nothing changes; marks only go (``_settle``).
    4. Lines that are the same line of the same repeated window in two places are one class: the
       copies of one line. Every class so has lines in two or more units.

    The answer is plain data, and the same in whatever order ``units`` names its units and files::

        {"units": [the id of every unit given, sorted],
         "files": {path: {"unit": the unit it counts for,
                          "numbers": [the number in the file of each line that ``lines`` reads],
                          "sizes": [the characters outside white space of each],
                          "classes": [the number of its class; None for a line that is not marked]}}}

    The classes are numbered from 1 in the order of their first line, by path and then by line.
    """
    root, kept, owner = Path(root), set(kept), {}
    for unit in sorted(units):
        for name in units[unit]:
            owner.setdefault(name, unit)
    names, numbers, sizes, windows = [], [], [], {}
    for name in sorted(owner):
        if name in kept:
            continue
        path = root / name
        try:
            if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= MAX_FILE:
                continue
            data = path.read_bytes()
        except OSError:
            continue
        if not product_drafts.is_text(data):
            continue
        read = lines(data, name)
        texts = [text.encode("utf-8") for _, text in read]
        for start in range(len(texts) - MIN_LINES + 1):
            key = hashlib.blake2b(b"\n".join(texts[start:start + MIN_LINES]), digest_size=16).digest()
            windows.setdefault(key, []).append((len(names), start))
        names.append(name)
        numbers.append([number for number, _ in read])
        sizes.append([sum(map(len, text.split())) for _, text in read])
    unit_of = [owner[name] for name in names]

    def across(places):
        return len(places) > 1 and len({unit_of[at] for at, _ in places}) > 1

    # 2 and 3. (The keys stand in the order their first windows were read in, files by path: no order of hashes.)
    live, whole = {key: places for key, places in windows.items() if across(places)}, b"\1" * MIN_LINES
    del windows
    marks = [bytearray(len(of)) for of in sizes]
    counts = [bytearray(len(of)) for of in sizes]  # 1 at the first line of every window that counts
    key_at = [[None] * len(of) for of in sizes]    # and there the window's key
    spread = {}                                    # key -> {unit: its windows that count}
    for key, places in live.items():
        held = spread[key] = {}
        for at, start in places:
            marks[at][start:start + MIN_LINES] = whole
            counts[at][start], key_at[at][start] = 1, key
            held[unit_of[at]] = held.get(unit_of[at], 0) + 1
    again = []

    def unmark(at, start):
        """The window that starts at the line ``start`` of the file ``at`` counts no longer: of
        its lines those go that no other window holds (the windows before it hold its first
        lines and those behind it its last, so the lines that go follow each other)."""
        counts[at][start] = 0
        gone = [line for line in range(start, start + MIN_LINES)
                if counts[at].find(1, max(0, line - MIN_LINES + 1), line + 1) < 0]
        for line in gone:
            marks[at][line] = 0
        if gone:
            again.extend(((at, gone[0] - 1), (at, gone[-1] + 1)))

    def drop(at, first, end):
        """The windows of a short run count no longer, for their keys either: a key that is left
        with windows in one unit is repeated no longer, and none of its windows counts."""
        for start in range(first, end - MIN_LINES + 1):
            if counts[at][start]:
                unmark(at, start)
                held = spread[key_at[at][start]]
                held[unit_of[at]] -= 1
                if not held[unit_of[at]]:
                    del held[unit_of[at]]
                    if len(held) < 2:
                        for other, first_line in live.pop(key_at[at][start]):
                            if counts[other][first_line]:
                                unmark(other, first_line)

    _settle(range(len(marks)), marks, sizes, again, drop)
    live = {key: [place for place in places if counts[place[0]][place[1]]] for key, places in live.items()}
    # 4. Every line has a number over all files; a class is known by the lowest number among its lines.
    offset, total = [], 0
    for of in sizes:
        offset.append(total)
        total += len(of)
    parent = list(range(total))

    def top(line):
        while parent[line] != line:
            parent[line] = parent[parent[line]]
            line = parent[line]
        return line

    for places in live.values():
        home = offset[places[0][0]] + places[0][1]
        for at, start in places[1:]:
            for step in range(MIN_LINES):
                one, other = top(home + step), top(offset[at] + start + step)
                if one != other:
                    parent[max(one, other)] = min(one, other)
    number, files = {}, {}
    for at, name in enumerate(names):
        classes = [number.setdefault(top(offset[at] + line), len(number) + 1) if mark else None
                   for line, mark in enumerate(marks[at])]
        files[name] = {"unit": unit_of[at], "numbers": numbers[at], "sizes": sizes[at], "classes": classes}
    return {"units": sorted(units), "files": files}


def measure(found):
    """How much the files that ``find`` read hold and repeat, in characters outside white space::

        {"files": the files read, "characters": all their lines, "repeated": the marked lines,
         "saves": what keeping one copy of every repeated line would take away,
         "units": {unit: {"characters": n, "repeated": n}}}

    ``saves`` counts each class's lines but one: an upper bound of what moving the passages into
    shared files can save. Every unit given to ``find`` is named, also one none of whose files
    was read."""
    units = {unit: {"characters": 0, "repeated": 0} for unit in found["units"]}
    once = {}  # class -> the characters of one copy of its line
    for name in sorted(found["files"]):
        entry = found["files"][name]
        mine = units[entry["unit"]]
        for size, group in zip(entry["sizes"], entry["classes"]):
            mine["characters"] += size
            if group is not None:
                mine["repeated"] += size
                once[group] = size
    repeated = sum(unit["repeated"] for unit in units.values())
    return {"files": len(found["files"]), "characters": sum(unit["characters"] for unit in units.values()),
            "repeated": repeated, "saves": repeated - sum(once.values()), "units": units}


def _judged(names, files):
    """The files ``names`` (sorted) judged as one group that knows no other file: what they repeat
    among themselves. Only a class with lines in two or more units among these files counts. A
    run ends where the lines stop being of such a class, and a run of fewer than MIN_LINES lines
    or MIN_CHARACTERS characters is dropped; its lines then count for their classes no longer,
    so the two rules are asked again until nothing changes, as ``find`` does it (``_settle``)::

        {"files": [those with a passage], "sizes": {file: its repeated characters}, "repeated": n, "saves": n,
         "passages": [{"file": path, "first": line, "last": line, "also_in": [paths]}]}

    Of a whole component nothing is dropped: its figures are those ``find`` marked."""
    live = {name: bytearray(group is not None for group in files[name]["classes"]) for name in names}
    places, units, again = {}, {}, []  # class -> its lines: [(file, line)]; class -> {unit: its lines that still count}
    for name in names:
        unit = files[name]["unit"]
        for line, group in enumerate(files[name]["classes"]):
            if group is not None:
                places.setdefault(group, []).append((name, line))
                held = units.setdefault(group, {})
                held[unit] = held.get(unit, 0) + 1

    def unmark(name, line):
        live[name][line] = 0
        again.extend(((name, line - 1), (name, line + 1)))

    def drop(name, first, end):
        """The lines of a short run count no longer, for their classes either: of a class that
        is left with lines in one unit no line counts."""
        entry = files[name]
        for line in range(first, end):
            if live[name][line]:
                unmark(name, line)
                held = units[entry["classes"][line]]
                held[entry["unit"]] -= 1
                if not held[entry["unit"]]:
                    del held[entry["unit"]]
                    if len(held) < 2:
                        for other, there in places[entry["classes"][line]]:
                            if live[other][there]:
                                unmark(other, there)

    for group, held in units.items():
        if len(held) < 2:
            for name, line in places[group]:
                unmark(name, line)
    _settle(names, live, {name: files[name]["sizes"] for name in names}, again, drop)
    holders, once, sizes, passages = {}, {}, {}, []
    for name in names:
        for size, group, mark in zip(files[name]["sizes"], files[name]["classes"], live[name]):
            if mark:
                holders.setdefault(group, set()).add(name)
                once[group] = size
                sizes[name] = sizes.get(name, 0) + size
    for name in names:
        entry = files[name]
        for first, end in _runs(live[name]):
            also = set().union(*(holders[group] for group in set(entry["classes"][first:end]))) - {name}
            passages.append({"file": name, "first": entry["numbers"][first], "last": entry["numbers"][end - 1],
                             "also_in": sorted(also)})
    repeated = sum(sizes.values())
    return {"files": sorted(sizes), "sizes": sizes, "repeated": repeated, "saves": repeated - sum(once.values()),
            "passages": passages}


def _cut(names, files, cap):
    """The pieces that the files ``names`` of one component are cut into, each of at most ``cap``
    repeated characters or else one pair of files: every file starts as a piece, and the pairs of
    files are taken in the order of the characters they share (the classes with a line in both,
    each class once a pair), the most first and the pair's paths among equals; the two pieces of
    a pair become one where that one stays within the cap.

    A file that so fits to no other is left alone, and alone it repeats nothing across units. The
    pairs are therefore taken once more, in the same order: two files of different units that are
    both still alone become one piece whatever they hold. A component that cannot be cut by
    files, two near copies that hold more than the cap together, is so still a piece, and the cap
    takes nothing from what fitted within it."""
    total, holders = {}, {}
    for name in names:
        total[name] = 0
        for size, group in zip(files[name]["sizes"], files[name]["classes"]):
            if group is not None:
                total[name] += size
                holders.setdefault(group, (size, set()))[1].add(name)
    together = {}  # the files that hold a class -> the characters of all the classes that just these files hold
    for size, held in holders.values():
        key = tuple(sorted(held))
        together[key] = together.get(key, 0) + size
    shared = {}
    for held, size in together.items():
        for at, one in enumerate(held):
            for other in held[at + 1:]:
                shared[one, other] = shared.get((one, other), 0) + size
    piece = {name: name for name in names}

    def top(name):
        while piece[name] != name:
            piece[name] = piece[piece[name]]
            name = piece[name]
        return name

    pairs = [pair for pair, _ in sorted(shared.items(), key=lambda pair: (-pair[1], pair[0]))]
    for one, other in pairs:
        one, other = top(one), top(other)
        if one != other and total[one] + total[other] <= cap:
            piece[other] = one
            total[one] += total[other]  # (a piece's characters stand at the file the others were joined to)
    pieces = {}
    for name in names:
        pieces.setdefault(top(name), []).append(name)
    for one, other in pairs:  # (a pair's paths are sorted, and so is the piece they become)
        if len(pieces.get(one, "")) == len(pieces.get(other, "")) == 1 and files[one]["unit"] != files[other]["unit"]:
            pieces[one] += pieces.pop(other)
    return list(pieces.values())


def _shared(number, piece, hosted, taken):
    """The path of the new file of the group with the number ``number``: beside the file among
    ``hosted`` (the host unit's files of the group) that holds the most repeated characters, and
    with a suffix the group's files say (see ``groups``). A path that is ``taken`` gets a number
    before its suffix; the path answered is then taken as well."""
    sizes, by_suffix = piece["sizes"], {}
    beside = min(hosted, key=lambda name: (-sizes[name], name))
    for name in piece["files"]:
        suffix = PurePosixPath(name).suffix
        by_suffix[suffix] = by_suffix.get(suffix, 0) + sizes[name]
    family = [suffix for suffix in by_suffix if suffix.lower() in C_FAMILY]
    if family:
        suffix = family[0] if len(family) == 1 and family[0].lower() in HEADERS else ".inc"
    else:
        suffix = min(by_suffix, key=lambda suffix: (-by_suffix[suffix], suffix))
    stem = posixpath.join(posixpath.dirname(beside), "shared_%d" % number)
    name, more = stem + suffix, 0
    while name in taken:
        more += 1
        name = "%s_%d%s" % (stem, more, suffix)
    taken.add(name)
    return name


def groups(found, depends=None, cap=CAP, taken=(), least=None):
    """The files that share passages, cut into the groups one author each is given::

        {"characters": n, "repeated": n, "saves": n, "files": n,   # of all files read, as ``measure`` says them
         "groups": [{"id": "passages-1", "host": unit, "units": [the host, then the others sorted],
                     "files": [paths sorted], "file": "the path of the one new file the passages move into",
                     "repeated": n, "saves": n,
                     "passages": [{"file": path, "first": line, "last": line, "also_in": [paths sorted]}],
                     "passages_more": k}],
         "left_out": [{"files": [paths sorted], "reason": "small" | "ring" | "cut", "saves": n}]}

    ``found``: what ``find`` answered. Two files are linked when a class has a line in each, and
    the files that are linked, directly or through others, are one component: a group as it is
    found. It has files of two or more units, as every class has.

    The cap. A component whose files hold more than ``cap`` repeated characters is cut into pieces
    by files (``_cut``: the pairs that share the most stay together first). Each piece is then
    judged as if there were no other file (``_judged``): only what its own files repeat across
    its own units counts, a passage ends where that ends, and what is left of a passage below
    MIN_LINES lines or MIN_CHARACTERS characters is none. A piece with a passage is a group, and
    its ``repeated``, ``saves`` and ``files`` (those with a passage) are of that judgement; a
    component within the cap is one group with all it holds. What a cut costs is said once a
    component, under ``left_out`` with the reason "cut": the files that ended in no group (there
    may be none), and as ``saves`` the component's saves less those of the groups cut from it.
    Only a group of two files may hold more than the cap: two files of different units that share
    lines and fit to no other file are a piece together whatever they hold, because a pair cannot
    be cut by files and would else be no group at all. What its author is told of it is bounded
    like any group's (MAX_TOLD).

    A group whose ``saves`` are below ``least`` (MIN_SAVES where None) is left out with the reason
    "small", its files and its saves: one copy of its passages would take away less than the call
    of an author is worth, and what little it moves could still alter the product. It has no
    number, and its units need nothing through it.

    The groups are taken in the order of their first path, and numbered so from 1.

    The host is the unit whose author writes the new file and in whose folder it lies; the
    group's other units then need that unit. ``depends``: {unit: the units it needs}; a unit it
    does not name needs none. A unit may host a group when it reaches no other unit of the
    group, through what the units need and through what the groups before made them need (each
    other unit of a group needs its host): a host that needed a unit which now needs the host
    would close a ring. Of the units that may, the one with the most repeated characters in the
    group's files hosts, the first by id among equals. A group none of whose units may host is
    left out with the reason "ring", its files and its saves, and has no number. (Needs without
    a ring leave no group out: among units that do not need each other in a ring, one reaches
    none of the others. Only a ring that ``depends`` itself holds does.)

    The new file lies in the folder of the host's file of the group that holds the most repeated
    characters (the first by path among equals) and is named ``shared_<the group's number>``.
    Where the group has files of the C family (C_FAMILY, whatever the case of a suffix), they
    alone say its suffix, and a script or a shader that rides with them says nothing: the one
    suffix they all have, as it is written, where that is a header's (HEADERS), and ".inc"
    otherwise: never one that a build's pattern would compile on its own. In a group without
    such a file it is the suffix that holds the most repeated characters among the group's
    files, the first by the alphabet among equals; it may be none.
    ``taken``: the paths that exist (the tree's files). While the path is one of them, a folder
    that one of them lies in, a file that ``find`` read or another group's, it gets "_1", "_2"
    and so on before the suffix.

    ``passages``: the group's passages in the order of file and line, each with the numbers of
    its first and last line in the file as it is written and with the group's other files that
    hold a copy of one of its lines; MAX_TOLD of them at most, and where there are more, their
    number under ``passages_more`` (no such key otherwise).

    The saves of the groups and of what is left out add up to the saves of all files.
    """
    files = found["files"]
    names = sorted(name for name, entry in files.items() if any(group is not None for group in entry["classes"]))
    first, piece = {}, {name: name for name in names}  # first: class -> the first file with a line of it

    def top(name):
        while piece[name] != name:
            piece[name] = piece[piece[name]]
            name = piece[name]
        return name

    for name in names:
        for group in files[name]["classes"]:
            if group is not None and first.setdefault(group, name) != name:
                one, other = sorted((top(first[group]), top(name)))
                piece[other] = one
    components = {}  # (in the order of their first paths: the names are sorted, and a component stands at its first)
    for name in names:
        components.setdefault(top(name), []).append(name)
    candidates, left = [], []
    for order, component in enumerate(components.values()):
        whole = _judged(component, files)
        pieces = [whole] if whole["repeated"] <= cap else [_judged(part, files) for part in _cut(component, files, cap)]
        pieces = [judged for judged in pieces if judged["passages"]]
        candidates.extend((order, judged) for judged in pieces)
        grouped = {name for judged in pieces for name in judged["files"]}
        lost = whole["saves"] - sum(judged["saves"] for judged in pieces)
        if lost > 0:  # (never of a component that was not cut: its one piece is all of it)
            left.append((order, 1, {"files": [name for name in component if name not in grouped], "reason": "cut",
                                    "saves": lost}))
    needs = {unit: set(others) for unit, others in (depends or {}).items()}

    def reached(unit):
        seen, queue = set(), list(needs.get(unit, ()))
        while queue:
            other = queue.pop()
            if other not in seen:
                seen.add(other)
                queue.extend(needs.get(other, ()))
        return seen

    taken, told = set(taken) | set(files), []
    for name in list(taken):  # the folders the files lie in: a new file cannot have the path of one
        while "/" in name and (name := name.rpartition("/")[0]) not in taken:
            taken.add(name)
    least = MIN_SAVES if least is None else least
    for order, judged in sorted(candidates, key=lambda candidate: candidate[1]["files"][0]):
        if judged["saves"] < least:
            left.append((order, 0, {"files": judged["files"], "reason": "small", "saves": judged["saves"]}))
            continue
        by_unit = {}
        for name in judged["files"]:
            by_unit[files[name]["unit"]] = by_unit.get(files[name]["unit"], 0) + judged["sizes"][name]
        free = [unit for unit in by_unit if not reached(unit) & (set(by_unit) - {unit})]
        if not free:
            left.append((order, 0, {"files": judged["files"], "reason": "ring", "saves": judged["saves"]}))
            continue
        host = min(free, key=lambda unit: (-by_unit[unit], unit))
        for unit in by_unit:
            if unit != host:
                needs.setdefault(unit, set()).add(host)
        number = len(told) + 1
        group = {"id": "passages-%d" % number, "host": host, "units": [host] + sorted(set(by_unit) - {host}),
                 "files": judged["files"],
                 "file": _shared(number, judged, [name for name in judged["files"] if files[name]["unit"] == host], taken),
                 "repeated": judged["repeated"], "saves": judged["saves"], "passages": judged["passages"][:MAX_TOLD]}
        if len(judged["passages"]) > MAX_TOLD:
            group["passages_more"] = len(judged["passages"]) - MAX_TOLD
        told.append(group)
    figures = measure(found)
    # What is left out stands in the order of the components, a component's small groups and rings before what
    # its cut cost.
    return {"characters": figures["characters"], "repeated": figures["repeated"], "saves": figures["saves"],
            "files": figures["files"], "groups": told,
            "left_out": [entry for _, _, entry in sorted(left, key=lambda entry: entry[:2])]}


def _listed(root):
    """The files of the tree ``root`` that a measure alone is taken over, sorted: those Git lists
    below it where it lists any, else every file below it outside the directories whose name
    starts with a dot (a folder Git knows nothing of is measured as it lies there)."""
    try:
        listed = run_git(root, "ls-files", "-z", timeout=LIST_SECONDS)
        names = [] if listed.returncode else [os.fsdecode(name) for name in listed.stdout.split(b"\0") if name]
    except (OSError, RuntimeError, subprocess.SubprocessError):
        names = []
    if not names:
        for directory, below, here in os.walk(root):
            below[:] = [name for name in below if not name.startswith(".")]
            names.extend(os.path.relpath(os.path.join(directory, name), root).replace(os.sep, "/") for name in here)
    return sorted(names)


def main(argv=None):
    """``python -m nanolize.product_passages ROOT [--manifest FILE] [--depth N] [--least N] [--json]``: what
    the units of the tree ROOT repeat, measured alone. The units are those of a manifest (its
    ``capabilities``: each one's ``id`` with its ``files``, or its ``paths`` as a generated
    product manifest writes them; one without files is no unit; what it says under
    ``depends_on`` is what the unit needs). Without a manifest a unit is the first N folders of
    a file's path (one by default; a file at the top is of the unit "."), over the files of
    ``_listed``. Prints the figures, one a line: the files read, their characters, the repeated
    ones and the saves with their shares of the characters, the groups, and what was left out.
    ``--least``: the characters a group saves at least (MIN_SAVES where not named). ``--json``: what
    ``groups`` answers instead, without each group's passages."""
    parser = argparse.ArgumentParser(prog="python -m nanolize.product_passages")
    parser.add_argument("root")
    parser.add_argument("--manifest")
    parser.add_argument("--depth", type=int, default=1)
    parser.add_argument("--least", type=int)
    parser.add_argument("--json", action="store_true")
    options = parser.parse_args(argv)
    if options.depth < 1:
        parser.error("--depth is the number of folders that name a unit: 1 or more")
    root = Path(options.root).resolve()
    listed, units, depends = _listed(root), {}, {}
    if options.manifest:
        with open(options.manifest, encoding="utf-8") as source:
            manifest = json.load(source)
        for node in manifest.get("capabilities") or ():
            names = node.get("files") or node.get("paths")
            if names:
                units[node["id"]], depends[node["id"]] = list(names), list(node.get("depends_on") or ())
    else:
        for name in listed:
            units.setdefault("/".join(name.split("/")[:-1][:options.depth]) or ".", []).append(name)
    result = groups(find(root, units), depends, taken=listed, least=options.least)
    if options.json:
        for group in result["groups"]:
            group.pop("passages")
            group.pop("passages_more", None)
        print(json.dumps(result, indent=1, sort_keys=True))
        return 0
    share = lambda count: 100.0 * count / result["characters"] if result["characters"] else 0.0  # noqa: E731
    print("files: %d" % result["files"])
    print("characters: %d" % result["characters"])
    print("repeated: %d (%.1f %%)" % (result["repeated"], share(result["repeated"])))
    print("saves: %d (%.1f %%)" % (result["saves"], share(result["saves"])))
    print("groups: %d" % len(result["groups"]))
    print("left out: %d" % len(result["left_out"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
