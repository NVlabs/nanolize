# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Which lines of the scripts Node ran did not run: the part of a product job's hint
(product_coverage) that Node counts by itself.

A Node process that is started with ``NODE_V8_COVERAGE=<directory>`` writes there, when it ends,
one record: for every script it loaded the script's functions and, nested in each, ranges of the
script's text with the times each ran. ``environment`` makes that directory and answers the
variable a render is given; ``read`` reads the records the render left and tells, for the files it
is asked about, the lines that ran, the lines that never ran and the functions that never ran.

How a record is read. A range is two offsets into the text of the script as Node compiled it,
counted in the units of UTF-16 (a character outside the basic plane is two). Measured with Node
18.20, 20.18, 22.6, 24.22 and 26.15: that text is the file's, read as UTF-8, with its ``#!`` line
and its carriage returns where they are and nothing put before it (a CommonJS file has no wrapper
in its offsets); a byte-order mark stays in the text of a CommonJS file and is taken off an ES
module's.
So a record is taken for a file's where its outermost range is as long as the file's text, with
that mark or without it, and for no other: the file was changed since, a loader compiled another
text under its name, or this Node counts another way. Ranges nest; the innermost range that holds
a character decides whether the character ran, and of two ranges that are the same the one that
ran. A line ends at a line feed, as the tools an author reads a file with count them. A line ran
where one of its characters that is no white space ran in any process; it never ran where it has
such a character and every one of them lies, in every process that recorded the script, in a range
that never ran. A function never ran where its own range has the count 0 wherever it is recorded
and no character within it ran anywhere.

Two kinds of range hold text that is not theirs, and of what they alone hold nothing is told: such
a line is neither one that ran nor one that never ran (measured with the same versions). V8
makes a function of a class's fields (its name stands in angle brackets) and gives it the extent of
the class's body, in the older versions of the whole class: where no object of the class was made
its count is 0, and it holds the static members, the names that are worked out and the class the
class extends, all of which ran when the class was made. Under such a function V8 leaves a method
of the class that never ran out of the record, and nothing is told of it; from V8 13.6 (Node 24)
the function is the fields alone, and the method is listed by itself and told. And the range of a
method whose name is worked out (``[key()]() {}``) begins at that name, which ran when its class or
object was made though the method never did: a function with the count 0 that has a ``[`` before
its first ``(`` is taken for one. V8 counts a block where it is entered: what stands after a call
that threw is taken as run, which errs to the silent side.

It is a hint and nothing more, as all of product_coverage is. Where it cannot know, it is silent. A
script no process recorded is absent from the answer: nothing tells a script that was never loaded
from one whose only process was killed. The records are written by the render, that is by code of
the project, and they are read outside its sandbox: regular files directly in that directory alone,
opened without following a link, at most ``MAX_RECORDS`` of them of at most ``MAX_RECORD_BYTES``
each, and no byte is written anywhere. Where one of them cannot be read so, is cut off or is not
the JSON Node writes, a process's scripts are not known, and nothing is said of any script. Where
what a record says of one script is not what Node writes (an offset that is no whole number or
lies outside the text, two ranges that cross), nothing is said of that script; and nothing of a
script of more than ``MAX_SCRIPT_BYTES``.

What stays, and it is a limit that cannot be excluded from the records alone (measured with the
same three versions). A process writes its record where it ends in the ordinary way: at the end of
its work, by ``process.exit``, by an error nothing caught, by a signal it sent itself; a worker
thread writes one of its own, also one that was terminated. A process that another one ended by a
signal (SIGTERM, SIGINT, SIGKILL) or that aborted writes none, and no trace of it is left. So
where several processes loaded one script and one of them was killed (a server the render starts
and stops by a signal, beside a process that ends by itself), a line that only the killed one ran
is told as one that never ran.
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right
import json
import os
from pathlib import Path
import re
import stat
import time
import urllib.parse

EXTENSIONS = (".js", ".mjs", ".cjs")
VARIABLE = "NODE_V8_COVERAGE"
MAX_RECORDS = 20000            # the records of one render that are read
MAX_RECORD_BYTES = 64 << 20    # ... and the size of one of them
MAX_SCRIPT_BYTES = 16 << 20    # the size of a script whose lines are told
MAX_NAME = 200                 # the length of a function's name that is told
NEVER, UNTOLD, RAN = 0, 1, 2   # what a range says of its characters; of two that say it of one character the greater
_MARK = "\ufeff"               # the byte-order mark: white space to Node, and none to str.isspace


_WIDE = re.compile("[%s-%s]" % (chr(0x10000), chr(0x10FFFF)))  # a character that is two units of UTF-16


class _Unknown(ValueError):
    """What a record says is not what Node writes."""


def _home(directory):
    return Path(directory).resolve() / "data" / "node"


def environment(directory):
    """Make the place of Node's records in ``directory`` (the one product_coverage.environment prepares)
    and answer the variable a render is given for it: ``{"NODE_V8_COVERAGE": "<directory>/data/node"}``.
    Every Node process the render starts inherits it and writes its record there."""
    home = _home(directory)
    home.mkdir(parents=True, exist_ok=True)
    return {VARIABLE: str(home)}


def _past(deadline):
    if deadline is not None and time.monotonic() >= deadline:
        raise TimeoutError("The time of the batch ended while the records of the render's Node processes were read")


def _bytes(name, limit, folder=None):
    """The bytes of a regular file of at most ``limit`` bytes, opened without following a link (and
    without waiting for a pipe's other end); None for anything else. ``folder``: the open directory
    the name is one of."""
    try:
        handle = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC, dir_fd=folder)
    except (OSError, ValueError):
        return None
    try:
        if not stat.S_ISREG(os.fstat(handle).st_mode):
            return None
        parts, size = [], 0
        while size <= limit:
            part = os.read(handle, min(1 << 20, limit + 1 - size))
            if not part:
                return b"".join(parts)
            parts.append(part)
            size += len(part)
        return None
    except OSError:
        return None
    finally:
        os.close(handle)


def _records(directory, deadline=None):
    """What each record of a render says (the JSON of each, read one at a time), in the order of their
    names. _Unknown where one is not read: more than MAX_RECORDS, no regular file, too large, no JSON."""
    try:
        folder = os.open(str(_home(directory)), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    except FileNotFoundError:
        return  # no place for records: no render was given the variable
    except OSError:
        raise _Unknown("the place of the records is no folder") from None
    try:
        names = []
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    names.append(entry.name)
                    if len(names) > MAX_RECORDS:
                        raise _Unknown("more records than are read")
        except OSError:
            raise _Unknown("the place of the records cannot be listed") from None
        for name in sorted(names):
            _past(deadline)
            data = _bytes(name, MAX_RECORD_BYTES, folder)
            try:
                yield json.loads(data)
            except (TypeError, ValueError, RecursionError, MemoryError):
                raise _Unknown("a record that is not read") from None
    finally:
        os.close(folder)


def recorded(directory):
    """Whether a render left any record of a Node process in ``directory``."""
    try:
        with os.scandir(_home(directory)) as entries:
            return any(True for _ in entries)
    except OSError:
        return False


def _file(url, tree):
    """The file of the tree a script's ``url`` names (its path below ``tree``), or None. Only ``file:``
    URLs name files: Node's own modules are ``node:...``, and text that was evaluated has a name of
    its own. A module that was imported with a query or a fragment is the file before them."""
    if not url.startswith("file:///"):
        return None
    path = url[len("file://"):].split("?", 1)[0].split("#", 1)[0]
    try:
        path = os.path.realpath(urllib.parse.unquote(path, errors="surrogateescape"))
    except (OSError, ValueError):  # ValueError: a zero byte
        return None
    return path[len(tree) + 1:] if path.startswith(tree + os.sep) else None


def _whole(number):
    return type(number) is int and number >= 0


def _listed(functions):
    """[(name, [(start, end, RAN or NEVER), ...])] of one script as a record lists its functions;
    _Unknown where that is not what Node writes."""
    if not isinstance(functions, list):
        raise _Unknown("no list of functions")
    found = []
    for function in functions:
        ranges = function.get("ranges") if isinstance(function, dict) else None
        if not isinstance(ranges, list) or not ranges:
            raise _Unknown("a function without ranges")
        own = []
        for held in ranges:
            if not isinstance(held, dict):
                raise _Unknown("a range that is no object")
            start, end, count = held.get("startOffset"), held.get("endOffset"), held.get("count")
            if not (_whole(start) and _whole(end) and _whole(count)) or start > end:
                raise _Unknown("offsets or a count that are no whole numbers, or a range that ends before it starts")
            own.append((start, end, RAN if count else NEVER))
        name = function.get("functionName")
        found.append((name if isinstance(name, str) else "", own))
    return found


def _spans(ranges):
    """The stretches [(start, end, RAN or UNTOLD)] of ranges (start, end, what it says) that nest: the
    innermost range that holds a character decides, and of two that are the same the greater word.
    _Unknown where two ranges cross."""
    found, open_, at = [], [], 0  # open_: (end, what it says) of the ranges around the place ``at``, outermost first

    def close():
        nonlocal at
        end, says = open_.pop()
        if says and end > at:
            found.append((at, end, says))
        at = max(at, end)

    for start, end, says in sorted(ranges, key=lambda held: (held[0], -held[1], held[2])):
        while open_ and open_[-1][0] <= start:
            close()
        if open_:
            if end > open_[-1][0]:
                raise _Unknown("two ranges cross")
            if open_[-1][1] and start > at:
                found.append((at, start, open_[-1][1]))
        at = max(at, start)
        open_.append((end, says))
    while open_:
        close()
    return found


class _Script:
    """What the records say of one file of the tree, added record by record."""

    def __init__(self, path):
        data = _bytes(str(path), MAX_SCRIPT_BYTES)
        self.text = None if data is None else data.decode("utf-8", "replace")
        self.known = False  # a record was added
        if self.text is not None:
            self.units = len(self.text.encode("utf-16-le", "surrogatepass")) // 2
            self.mark = int(self.text.startswith(_MARK))
            # per unit of the text: whether it ran in any process, and whether a process left it untold
            self.ran, self.untold = bytearray(self.units), bytearray(self.units)
            self.idle, self.busy = {}, set()  # the own ranges of functions with the count 0 (and a name), and with another
            # the places (in units) of the characters that are two units, to find a unit's character
            self.wide = [found.start() + number for number, found in enumerate(_WIDE.finditer(self.text))]

    def _not_its_own(self, name, start, end):
        """Whether a function's range (in units of the text) holds text that ran without it: one V8 made
        of a class's fields, or a method whose name is worked out (see the module's text)."""
        if name.startswith("<"):
            return True
        start, end = start - bisect_left(self.wide, start), end - bisect_left(self.wide, end)
        call = self.text.find("(", start, end)
        return self.text.find("[", start, end if call < 0 else call) >= 0

    def add(self, functions):
        """Add what one process recorded of the script; afterwards ``text`` is None where nothing can be said."""
        if self.text is None:
            return
        try:
            listed = _listed(functions)
            ranges = [held for _, own in listed for held in own]
            length = max(end for _, end, _ in ranges) if ranges else -1
            # The script's own function holds every other range: the text Node compiled is as long as it. That is
            # the file's text, or the file's text without its byte-order mark (the offsets then begin after it).
            shift = 0 if length == self.units else 1 if self.mark and length == self.units - 1 else None
            if shift is None or not any(start == 0 and end == length for start, end, _ in ranges):
                raise _Unknown("the record is not of this text")
            for name, own in listed:
                start, end, says = own[0]
                if says == NEVER and (start, end) != (0, length) and self._not_its_own(name, start + shift, end + shift):
                    own[0] = (start, end, UNTOLD)
            spans = _spans([held for _, own in listed for held in own])
        except _Unknown:
            self.text = None
            return
        for start, end, says in spans:
            (self.ran if says == RAN else self.untold)[start + shift:end + shift] = b"\x01" * (end - start)
        for name, own in listed:
            start, end, says = own[0]
            key = (start + shift, end + shift)
            if says == RAN:
                self.busy.add(key)
            elif says == NEVER and not self.idle.get(key):
                self.idle[key] = name
        self.known = True

    def answer(self):
        """The answer of ``read`` for the file, or None where nothing is said of it."""
        if self.text is None or not self.known:
            return None
        ran, untold, begins, code, lines, vague, line, at = self.ran, self.untold, [0], set(), set(), set(), 1, 0
        for character in self.text:
            wide = ord(character) > 0xFFFF
            if character == "\n":
                line += 1
                begins.append(at + 1)
            elif not character.isspace() and character != _MARK:
                code.add(line)
                if ran[at] or (wide and ran[at + 1]):
                    lines.add(line)
                elif untold[at] or (wide and untold[at + 1]):
                    vague.add(line)
            at += 2 if wide else 1
        starts, ends, at = [], [], ran.find(1)
        while at >= 0:  # the stretches that ran, for the question whether anything within a function did
            end = ran.find(0, at)
            end = self.units if end < 0 else end
            starts.append(at)
            ends.append(end)
            at = ran.find(1, end)

        def untouched(start, end):
            place = bisect_right(starts, start) - 1
            return not (place >= 0 and ends[place] > start) and not (place + 1 < len(starts) and starts[place + 1] < end)

        functions, whole, outer = set(), set(), 0
        for (start, end), name in sorted(self.idle.items(), key=lambda item: (item[0][0], -item[0][1])):
            if start >= end or (start, end) in self.busy or not untouched(start, end):
                continue
            if end == self.units and start <= self.mark:
                continue  # the script's own function: where it never ran its lines say so, and it has no name
            first, last = bisect_right(begins, start), bisect_right(begins, end - 1)
            if end > outer:  # not within a function that never ran and is told already
                whole.add((first, last))
                outer = end
            if name and len(name) <= MAX_NAME and name.isprintable():
                functions.add((first, name))
        return {"functions": [{"name": name, "line": first} for first, name in sorted(functions)],
                "never": code - lines - vague, "ran": lines, "whole": sorted(whole)}


def read(tree, directory, files, deadline=None):
    """What the Node processes of a render recorded of ``files`` (paths of ``tree``, where it ran), for
    those that end in EXTENSIONS and that a process recorded::

        {"src/draw.js": {"functions": [{"name": "ease", "line": 20}],   # named functions that never ran
                         "never": {21, 22, 31}, "ran": {1, 2, 20, 30},  # lines with code: none of it ran, some of it ran
                         "whole": [(20, 23)]}}                          # the lines of each function that never ran

    ``whole`` holds every function that never ran, named or not, but for the script's own and for
    one within another that is there. A file no process recorded is absent, and so is every file
    where a record was not read, and a file a record does not fit (see the module's text).
    ``deadline`` (monotonic): when the reading has to end (the batch's time); TimeoutError where it
    is past: half a reading is no hint.
    """
    tree = str(Path(tree).resolve())
    wanted = {name for name in files if name.endswith(EXTENSIONS)}
    scripts, names = {}, {}
    try:
        for record in _records(directory, deadline):
            if not isinstance(record, dict) or not isinstance(record.get("result"), list):
                raise _Unknown("no record of scripts")
            for script in record["result"]:
                url = script.get("url") if isinstance(script, dict) else None
                if not isinstance(url, str):
                    raise _Unknown("a script without a name")
                if url not in names:
                    names[url] = _file(url, tree)
                name = names[url]
                if name in wanted:
                    if name not in scripts:
                        scripts[name] = _Script(Path(tree) / name)
                    scripts[name].add(script.get("functions"))
    except _Unknown:
        return {}
    found = {}
    for name in sorted(scripts):
        _past(deadline)
        answer = scripts[name].answer()
        if answer is not None:
            found[name] = answer
    return found
