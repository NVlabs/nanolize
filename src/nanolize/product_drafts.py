# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What a product job holds an author's drafts to, beside what every job holds them to.

A product job's contract is its product: the files its render commands write. Its first candidate is
the original's own files and each author call makes one unit of them smaller in place. Three things
would let a candidate pass that comparison without the work, or would spoil the work of another call,
and each is refused when drafts become a candidate (rewrite.integrate with ``product``, and the save
of an implementation workspace's drafts):

- ``product_other_unit``: the drafts change or remove a file of another unit. A call is for one
  unit; the other units' files are there to be read and built, and another call, at the same time
  or later, makes them smaller. What a call changes outside its unit could not be attributed to it
  when the product differs, nor be taken back alone.
- ``product_outside_passages``: the one call that is for files of several units, the call that moves
  the passages a group of files repeats into one file they share (product_passages), changed,
  removed or added a file that is none of the group's and not the one new file the job named. Such
  a call's change is found and taken back by exactly those paths, and the group's information is
  measured over them, so nothing else is the call's: a second new file neither.
- ``product_binary_file``: a file that is not text and that the original's commit does not hold
  with the same bytes at the same path: media (a rendered frame, a clip, a sample), a compiled
  program, any binary data. The product has to be computed from source by the declared commands.
- ``product_embedded_data``: a text file, new or changed, that is mostly literal data beyond a
  size (tables of numbers, hexadecimal or base64 text, escaped bytes) and holds more of it than the
  original's file at that path. It is a plain first filter, for the careless case and with a
  sentence that names what was found: it knows a few ways of writing data and no more. A file the
  original holds with the same bytes is never refused, and one whose data did not grow is not
  either, so an author may cut a table the original has.
- ``product_unit_grew``: the guard that does not depend on how data is written. A unit's files in
  a candidate may not hold more INFORMATION than the same unit's files in the original: the size
  of the unit's files compressed (zlib, level 9, whole files in the order of their paths, with the
  files that calls for the unit added) is at most the same of the original's files and ALLOWANCE
  bytes; and the whole candidate's is at most that of the first candidate's files and the same
  allowance. (An allowance, because a call that only folds duplicates into one can leave files
  that compress to a few bytes more than they did, and no rendered product fits into two
  thousand bytes.) A stored product costs at least its own compressed size in any alphabet, split
  over files or diluted with comment, and a reduction never has to add information. Asked wherever a
  change enters a candidate: a save of an author's drafts, the save of a workspace's drafts, a
  merge. What it cannot see is said where the job reports: a project whose product is smaller than
  the code that computes it could hide the product inside what it removes.

Nothing here reads a reference, a fingerprint or a media file of the verifier's: the rules read the
drafts, the candidate the call started from and the original's commit.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import re

OTHER_UNIT = "product_other_unit"
BINARY_FILE = "product_binary_file"
EMBEDDED_DATA = "product_embedded_data"
UNIT_GREW = "product_unit_grew"
OUTSIDE_PASSAGES = "product_outside_passages"
REASONS = (OTHER_UNIT, BINARY_FILE, EMBEDDED_DATA, UNIT_GREW, OUTSIDE_PASSAGES)

# A text file is judged for the data it holds only when it holds at least this many characters of literal
# data (a 64x32 frame written as hexadecimal bytes is about 30,000), and is refused when they are more than
# this share of what it holds outside white space.
DATA_CHARACTERS = 8 * 1024
DATA_SHARE = 0.5
# What decides whether a file is text (is_text): a NUL byte anywhere in it, or more control bytes than
# CONTROL_SHARE of the bytes of one block of it, and the file is binary. Git's own rule and file(1)'s read a
# file's head so; here every byte lies in a block that is judged, because a head of comment would carry any
# binary behind it. A block is TEXT_BLOCK bytes and one starts at every half of that, so binary data of up to
# half a block lies whole in one block wherever it stands, and the share is that block's: text before or
# after it does not dilute it. A control byte is one below 0x20 that text is not written with (_CONTROL).
TEXT_BLOCK = 64 * 1024
CONTROL_SHARE = 0.02
_CONTROL = bytes(value for value in range(32) if value not in (7, 8, 9, 10, 11, 12, 13, 27))

# A numeric literal as the languages write one: decimal, hexadecimal, binary, with a fraction, an exponent,
# digit separators and a type suffix. Never the digits inside a name (``vec3``, ``x1``, ``a.b2``).
# No two repeats that stand side by side can take the same character (the fraction's digits follow a dot that
# is there, the suffix of a hexadecimal literal starts with a letter that is no hexadecimal digit): a run of
# digits that ends in a letter is given up in one pass over it, where the two repeats of one class that stood
# here before tried every split of the run between them, which took the square of its length.
_NUMBER = re.compile(r"(?<![A-Za-z0-9_$.])[-+]?(?:0[xX][0-9a-fA-F_']+(?:[uUlLjJnN][uUlLfFjJnN]*)?"
                     r"|0[bB][01_']+[uUlLfFjJnN]*"
                     r"|(?:\d[\d_']*(?:\.[\d_']*)?|\.\d[\d_']*)(?:[eEpP][-+]?\d+)?[uUlLfFjJnN]*)(?![A-Za-z0-9_$])")
# What may stand between two literals of one table.
_BETWEEN = re.compile(r"[\s,;:{}\[\]()]*\Z")
# Text that is encoded bytes: a long run of the base64 or hexadecimal alphabet that holds a digit, and runs
# of escaped bytes inside a string.
_ENCODED = re.compile(r"[A-Za-z0-9+/=_-]{64,}")
_ESCAPED = re.compile(r"(?:\\x[0-9a-fA-F]{2}|\\[0-7]{3}|\\u[0-9a-fA-F]{4}|\\U[0-9a-fA-F]{8}){4,}")


def is_text(data):
    """Whether the bytes ``data`` of a file are text, said of all of them: no NUL byte anywhere in
    the file, and in no block of it more control bytes than CONTROL_SHARE of the block's bytes. The
    blocks are TEXT_BLOCK bytes long and one starts at every multiple of half of that; the last
    ends with the file, and a file of no more than TEXT_BLOCK bytes is one block. So the share is
    a block's and not the file's: text before or after a block of binary data does not dilute it,
    and a few stray control bytes in a long source file leave it text. An encoding is not asked
    for: a source file in a legacy encoding is text."""
    if b"\0" in data:
        return False
    half = TEXT_BLOCK // 2
    # The bytes of each half block that are no control bytes: one pass over the file, whatever its size.
    plain = [len(data[start:start + half].translate(None, _CONTROL)) for start in range(0, len(data), half)]
    for index in range(max(1, len(plain) - 1)):
        size = min(len(data), (index + 2) * half) - index * half
        if sum(plain[index:index + 2]) < size * (1 - CONTROL_SHARE):
            return False
    return True


def literal_data(text):
    """How much of ``text`` is literal data: ``(data, total)`` in characters outside white space.
    Data is every numeric literal, what stands between two of them when that is only separators (a
    table's commas and brackets), every long run of the base64 or hexadecimal alphabet that holds
    a digit, and runs of escaped bytes. Lexical: no language is parsed, so a comment or a string
    that holds a table counts as the table it is."""
    total = len("".join(text.split()))
    data, blanked = 0, list(text)

    def take(found):
        nonlocal data
        data += found.end() - found.start()
        blanked[found.start():found.end()] = " " * (found.end() - found.start())

    for found in _ESCAPED.finditer(text):  # first: the digits of an escaped byte are no number
        take(found)
    rest, last = "".join(blanked), None
    for found in _NUMBER.finditer(rest):
        if last is not None:
            between = rest[last:found.start()]
            if _BETWEEN.match(between):
                data += len("".join(between.split()))
        last = found.end()
        take(found)
    for found in _ENCODED.finditer("".join(blanked)):
        if any(character.isdigit() for character in found.group()):
            data += found.end() - found.start()
    return min(data, total), total


def _decoded(data):
    return data.decode("utf-8", errors="replace")


def embedded(data, original=None):
    """Whether the text file with the bytes ``data`` is mostly literal data beyond the size a
    product job takes (DATA_CHARACTERS, DATA_SHARE) and holds more of it than ``original``, the
    bytes of the original's file at its path (None: the original has none there)."""
    if len(data) < DATA_CHARACTERS:
        return False
    held, total = literal_data(_decoded(data))
    if held < DATA_CHARACTERS or held <= total * DATA_SHARE:
        return False
    return original is None or not is_text(original) or held > literal_data(_decoded(original))[0]


class Original:
    """The files of the original's commit, as Git holds them: asked once for the commit's tree, and
    then for the bytes of a file only where a rule has to read them. ``git`` runs Git on the
    repository (arguments -> its standard output as bytes; a failure raises)."""

    def __init__(self, git, commit, subdir=""):
        self._git, self._commit = git, commit
        self._prefix = subdir.strip("/") + "/" if subdir and subdir.strip("/") not in ("", ".") else ""
        self._blobs = None

    def _tree(self):
        if self._blobs is None:
            found = {}
            listing = self._git("ls-tree", "-r", "-z", "--full-tree", self._commit)
            for entry in listing.split(b"\0"):
                if not entry:
                    continue
                meta, _, name = entry.partition(b"\t")
                mode, kind, blob = meta.split()[:3]
                name = name.decode("utf-8", errors="surrogateescape")
                if kind == b"blob" and mode != b"120000" and name.startswith(self._prefix):
                    found[name[len(self._prefix):]] = blob.decode("ascii")
            self._blobs = found
        return self._blobs

    def names(self):
        """The paths of the commit's files (no link, no submodule), as a set."""
        return set(self._tree())

    def same(self, name, data):
        """Whether the commit holds a file at ``name`` with exactly the bytes ``data``."""
        blob = self._tree().get(name)
        if blob is None:
            return False
        digest = hashlib.sha1 if len(blob) == 40 else hashlib.sha256
        return digest(b"blob %d\0" % len(data) + data).hexdigest() == blob

    def read(self, name):
        """The bytes of the commit's file at ``name``, or None where it holds none."""
        blob = self._tree().get(name)
        return None if blob is None else self._git("cat-file", "blob", blob)


def of_job(config, worktree):
    """The Original of the job with the configuration ``config``, read through its worktree."""
    from . import execution as ex
    return Original(lambda *arguments: ex._git(worktree, *arguments).stdout, config["base_commit"],
                    config.get("project_subdir", ""))


def changed(files, held, modes=None, held_modes=None):
    """The paths at which the drafts ``files`` ({path: sha256}) differ from the candidate they
    started from (``held``, the same; None or empty: no file at all): ``(changed or added, removed)``,
    each sorted. A file's mode is part of what it is: with ``modes`` and ``held_modes`` ({path:
    the permission bits}, as a candidate's archive keeps them), a file whose bytes are the
    candidate's and whose mode is not has changed (a launcher without its executable bit does not
    start, and the candidate's commit would differ in a file its record calls the same)."""
    held = held or {}
    different = {name for name, digest in files.items() if held.get(name) != digest}
    if modes is not None and held_modes is not None:
        different |= {name for name in files if name in held and name in modes and name in held_modes
                      and modes[name] != held_modes[name]}
    return sorted(different), sorted(set(held) - set(files))


ALLOWANCE = 2048  # bytes of compressed size a unit's files, and all files together, may hold beyond the original's
WHOLE = "the whole candidate"  # the name the measure of every file together is refused under


def information(parts):
    """How much the byte strings ``parts`` hold, taken together and in their order: the size of
    their zlib stream at level 9. Not a file's size and not a count of anything written in it:
    what does not compress is what a file holds, whatever alphabet it is written in."""
    import zlib
    stream, size = zlib.compressobj(9), 0
    for data in parts:
        size += len(stream.compress(data))
    return size + len(stream.flush())


def unit_information(root, files, units, added=None, kept=()):
    """The information of each unit's files among the drafts in ``root`` ({unit: size}) and of all of
    them together (under WHOLE). ``files``: the drafts' paths; ``units``: {unit: the paths its plan
    owns}; ``added``: {path: unit} for the files that calls added (a file a call adds counts for
    the unit the call was for); ``kept``: the paths the job keeps as the original's, which no
    measure counts. A unit's files are read whole, in the order of their paths."""
    root, kept, there = Path(root), set(kept), set(files)
    mine = {unit: set(names) & there for unit, names in units.items()}
    for name, unit in (added or {}).items():
        if name in there and unit in mine:
            mine[unit].add(name)
    read = lambda names: (Path(root, name).read_bytes() for name in sorted(names) if name not in kept)
    return {**{unit: information(read(names)) for unit, names in mine.items()}, WHOLE: information(read(there))}


def grown(now, before, allowance=ALLOWANCE):
    """The units whose files hold more information than the original's allow: ``{name: (now,
    allowed)}``. ``now``: unit_information of the drafts; ``before``: the same of the original's
    files (WHOLE: of the first candidate's). A unit may hold ``allowance`` bytes more than it did,
    and so may all files together. A unit ``before`` has no figure for is not judged."""
    found = {}
    for name, size in now.items():
        if name not in before:
            continue
        allowed = before[name] + allowance
        if size > allowed:
            found[name] = (size, allowed)
    return found


def grew(now, allowed):
    """What a refusal says of a unit that grew (grown's figures), beside its name."""
    return f"its files hold {now:,} bytes of information, and may hold {allowed:,}"


def problems(root, files, original, *, held=None, unit=None, kept=(), modes=None, held_modes=None, added=None,
             only=False, sources=None):
    """What a product job refuses of the drafts in ``root`` file by file: ``{reason: sorted paths}``
    for the reasons that have any (OTHER_UNIT, BINARY_FILE, EMBEDDED_DATA, OUTSIDE_PASSAGES; the
    measure of a unit's information is asked beside it: unit_information, grown).

    ``files``: the drafts that would become the candidate ({path: sha256}): a file that a build
    left in a directory no candidate takes is none of them, and is not judged (a path of the
    candidate at which the drafts still hold something is not removed either).
    ``original``: the Original of the job. ``held``: the files of the candidate the drafts started
    from ({path: sha256}). With ``unit`` (the paths the call may change or remove: its unit's
    files, with those its unit's calls added), a file outside ``unit`` that the drafts changed or
    removed is not the call's (OTHER_UNIT) when the original's commit holds it (another unit's, or
    one that no unit owns) or when a call for another unit added it (``added``: {path: the unit a
    file that the original does not hold counts for}). A new file is any call's to add: it counts
    for the unit of the call that adds it. Without ``unit`` nothing is another unit's (a merge, a
    restore, the first candidate). With ``only`` (the call is for a group of repeated passages, and
    ``unit`` holds the group's files and the one new file the job named), every path outside
    ``unit`` that the drafts changed, removed or added is refused, a new file too, and under a
    reason of its own (OUTSIDE_PASSAGES).
    ``sources``: {the new file of a group of repeated passages: the group's files}. Such a file holds
    what those files held, moved: literal data in it is stored data only where it is more than
    each of them holds in the original (a table two scenes repeat is the original's, once).
    ``kept``: the paths the job keeps as the original's whatever the drafts hold there (the
    manifest's carry): none of them is judged. ``modes`` and ``held_modes``: the permission bits of
    the drafts and of the candidate's files, by which a change of a mode alone is a change
    (changed).

    Only a file that the candidate the drafts started from does not hold with the same bytes and
    mode is read: what was taken into a candidate before is taken again."""
    import os
    root, kept, found = Path(root), set(kept), {}
    differing, removed = changed(files, held, modes, held_modes)
    removed = [name for name in removed if not os.path.lexists(root / name)]
    if unit is not None:
        allowed, known = set(unit), original.names() | set(added or ())
        foreign = sorted(name for name in (*differing, *removed)
                         if (only or name in known) and name not in allowed and name not in kept)
        if foreign:
            found[OUTSIDE_PASSAGES if only else OTHER_UNIT] = foreign
    binary, data = [], []
    for name in differing:
        if name in kept:
            continue
        content = (root / name).read_bytes()
        if original.same(name, content):
            continue  # the original's own file at its own path, whatever it holds
        if not is_text(content):
            binary.append(name)
        elif embedded(content) and all(embedded(content, original.read(path)) for path in (name, *(sources or {}).get(name, ()))):
            data.append(name)  # (the original's files are read only for a file that is mostly data)
    if binary:
        found[BINARY_FILE] = binary
    if data:
        found[EMBEDDED_DATA] = data
    return found


def unit_files(plan, scope=None, capabilities=None):
    """The files of the unit an author call of a product job is for, as a set: those of the scope
    ``scope`` of the plan's partition (scopes.find), else those the capabilities ``capabilities``
    own; None for a call that names neither (it is for the whole selection, and nothing is another
    unit's)."""
    if scope:
        from .scopes import find
        found = find(plan, scope)
        if found is not None:
            return set(found.get("files") or ())
    if capabilities:
        wanted = set(capabilities)
        return {name for node in plan.get("capabilities") or () if node.get("id") in wanted
                for name in node.get("files") or ()}
    return None
