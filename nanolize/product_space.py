# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Hidden values of a product's parameter space: renders no author could have stored.

A product job holds a candidate to what its declared commands render. An author of such a job
reads those commands, may run them, and so could keep what they render in place of the code that
renders it: every rule against that looks at the candidate's files, and a file can be written in
many ways. What no file can hold is the render of a command the author never saw. Where the
project supports a parameter over a range or a list (the block's ``space``, product_contract: a
width, a seed, a number of frames), the verifier draws a few of its values when the job freezes,
renders them on the original beside the declared commands, keeps those references on its own
side, and renders and compares them on the candidate before a delivery. A candidate that stored
the declared commands' films, or is right only for the sizes it was shown, differs there.

This module is the part that runs nothing: which values a space has, which of them a job draws,
the commands that render them, and what may be written down of them and where.

The draw. A job has a secret of its own (``secret``: 32 random bytes, kept in the job's private
directory of its product, product_contract.DIRECTORY, readable by its account alone). ``draw``
chooses the values from that secret and the block alone, so a job that is resumed draws the same
values again and writes them nowhere, and nobody who has not the secret can say which they are:
not a reader of this code, of the block, of another job's records, or of this job's sealed
contract. A value that a declared command already renders, or that would write a declared
command's file, is no hidden one (``seen``) and is never drawn. That holds only where clearly
more values are left than are drawn: a space of which one value is left is drawn the same by
every secret. So a block's space must leave ``needed`` values that are not seen (MIN_LEFT, or
PER_SAMPLE for each value it draws, whichever is more), and a block that leaves fewer is
refused when the manifest is read (product_contract.normalize asks ``left``).

The commands. ``commands(block, drawn)`` gives one command for each drawn value, shaped as a
normalized command of the block (``id`` ``hidden-<n>``, ``tier`` TIER, ``argv`` and ``outputs``
with the value written in, the space's ``cpus``, ``gpus`` and ``timeout``), and
``extended(block, drawn)`` the block with them after its own commands, so that whatever renders
a command of the block renders these by their ids. ``hidden`` is no tier a manifest may write:
an extended block is never a manifest's and is never normalized.

What is written down. The sealed contract of the job is exported and read by others, so it
holds of the draw only ``sealed(block, drawn, key)``: how many values were drawn and a
commitment, a digest of the values under the job's secret that says nothing of them and that
the job itself can open (``opens``): a later reader with the secret can show that the values
compared were the values frozen. The bundle that is exported of the contract states the same
two things and no more. The reference of a hidden command is kept like a command's,
by the hidden command's id and by the ORDER of its outputs, never by their paths, which hold the
value. A row of a comparison is told to others through ``row``, which leaves out the command
line, the paths and the value; ``counted`` says how many hidden values were compared and how
they ended, for a result and a page, which are the owner's. An AUTHOR is told one number,
``differing``: how many hidden values the candidate did not hold. ``named`` finds what would
give a drawn value away in a text (a test of every place an author can read).

The space itself is the project's public word (the block declares it) and may be told.
"""
from __future__ import annotations

import copy
import hashlib
import hmac
import itertools
import json
import os
from pathlib import Path
import re
import secrets

from . import product_contract

TIER = "hidden"                  # the tier of a command that renders a drawn value; no manifest may write it
PREFIX = "hidden-"               # its id is this and a number
SECRET = "space-secret"          # in the job's private directory of its product: the job's own secret, in hex
MIN_LEFT, PER_SAMPLE = 8, 4      # values a space must leave for the draw: MIN_LEFT, or PER_SAMPLE for each one drawn
LOOKED = 1 << 16                 # values of a space that are gone through, at most, to count those that are left
TRIES = 64                       # draws tried for each value wanted, before the values are gone through in order
SCAN = 4096                      # a space of at most this many values is gone through in order when draws fail
_DRAW, _COMMIT = b"nanolize product space draw 1\0", b"nanolize product space commitment 1\0"
_KEY = re.compile(r"[0-9a-f]{64}\Z")
_NUMBER = re.compile(r"[+-]?[0-9]{1,32}\Z")
# What a row of a comparison says of a hidden command to anybody but the verifier: how it ended, never what ran.
ROW = ("id", "tier", "status", "bytes_equal", "seconds", "reason", "difference", "renders")
# What the sealed contract keeps of one output of a hidden command: what a candidate's output is compared with.
# (``sha256``: the digests of the bytes of the kept file of each render of the original: what a kept film is
# held to before it is measured against or read again. A digest of bytes says nothing of the value.)
KEPT = ("digest", "digests", "envelope_sha256", "sha256")


def values(space):
    """Every value of ``space`` (the normalized ``space`` of a block) in its order: the whole
    numbers of its range (the upper end included where the step reaches it), or its list. A
    range is not written out: it may hold more values than a list should."""
    if "range" in space:
        stated = space["range"]
        return range(stated["from"], stated["to"] + 1, stated["step"])
    return list(space["values"])


def _written(text, value):
    return text.replace(product_contract.VALUE, str(value))


def command(block, value, name):
    """The command that renders ``value`` of the block's space, under the id ``name``, shaped as
    a normalized command of the block. ValueError where a path the value is written into is no
    path an output may have (the block's rule for a value keeps a slash and a leading dot out;
    the rule for a path is asked once more here, where the path exists)."""
    space = block["space"]
    outputs = [_written(path, value) for path in space["outputs"]]
    if not all(product_contract.is_output_path(path) for path in outputs) or len(set(outputs)) != len(outputs):
        raise ValueError("A value of the product's space gives no output path a command may write")
    made = {"id": name, "tier": TIER, "argv": [_written(item, value) for item in space["argv"]], "outputs": outputs}
    if "cpus" in space:
        made["cpus"] = space["cpus"]
    made["gpus"], made["timeout"] = space["gpus"], space["timeout"]
    return made


def _collides(first, second):
    """Whether two output paths are one file, or one lies on the path of the other."""
    return first == second or (first + "/").startswith(second + "/") or (second + "/").startswith(first + "/")


def _plain(argv):
    """A command line as it is held against another: ``--name=value`` as the two words ``--name``
    and ``value``, and a whole number without a sign or zeros that change nothing. So two
    spellings of one command line are one (``--width=32``, ``--width 32``, ``--width 032``). A
    spelling this does not know (``-w32``) stays another command line, and its value is drawn
    like any other: the hidden render is then the declared command's film, which guards less
    and passes nothing wrong."""
    words = []
    for item in argv:
        name, mark, value = item.partition("=")
        words += [name, value] if mark and name.startswith("-") else [item]
    return [str(int(word)) if _NUMBER.match(word) else word for word in words]


def seen(block, value):
    """Whether a declared command of ``block`` already renders ``value``, or renders into its
    place: the command line the value gives is a declared command's, however that one spells it
    (``_plain``), or a file it writes is (or lies on the path of) a declared output or the
    ranged form's. Such a value is no hidden one: the authors have read that command and may
    have run it. Nor is a value that cannot be written into a path of its own."""
    try:
        built = command(block, value, PREFIX + "0")
    except ValueError:
        return True
    declared = [path for item in block["commands"] for path in item["outputs"]]
    declared += (block.get("segment") or {}).get("outputs") or []
    line = _plain(built["argv"])
    return (any(_plain(item["argv"]) == line for item in block["commands"])
            or any(_collides(path, other) for path in built["outputs"] for other in declared))


def needed(space):
    """How many values a space must leave for the draw, beside those the declared commands
    render: MIN_LEFT, or PER_SAMPLE for each value it draws where that is more. With fewer, a
    reader of the block knows the draw, or most of it."""
    return max(MIN_LEFT, PER_SAMPLE * space["samples"])


def left(block, enough):
    """How many values of the block's space are not ``seen``, counted as far as ``enough``: what
    the block's rules hold against ``needed``. The values are gone through in their order, the
    first LOOKED of a long range: the declared commands can render only a few of them, so a
    space that is long enough has shown ``enough`` long before."""
    found = 0
    for value in itertools.islice(values(block["space"]), LOOKED):
        found += not seen(block, value)
        if found >= enough:
            break
    return found


def new_secret():
    """A secret for one job: 32 bytes of the system's random source, in hex."""
    return secrets.token_hex(32)


def _key(key):
    if not isinstance(key, str) or not _KEY.match(key):
        raise ValueError("A job's secret for its product's space is 64 hexadecimal characters")
    return bytes.fromhex(key)


def secret(job_dir, make=True):
    """The secret of the job in ``job_dir``: kept in the job's private directory of its product
    (product_contract.DIRECTORY/SECRET), for its account alone. Whoever asks again reads the same
    one, so a resumed job draws as it drew. The capture of the job's freeze makes it where there
    is none; whoever compares asks with ``make`` false and is answered None where it is gone,
    since a secret made after the freeze opens nothing the freeze sealed. ValueError for a file
    there that is no secret (nothing is drawn from a guess)."""
    directory = Path(job_dir) / product_contract.DIRECTORY
    path = directory / SECRET

    def read():
        if path.is_symlink() or not path.is_file():
            raise ValueError("The job's secret for its product's space is no ordinary file")
        key = path.read_text(encoding="ascii", errors="replace").strip()
        _key(key)
        return key

    if not make:
        return read() if path.is_symlink() or path.exists() else None
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    except FileExistsError:
        return read()
    with os.fdopen(handle, "w", encoding="ascii") as stream:
        key = new_secret()
        stream.write(key + "\n")
    return key


def forget(job_dir):
    """Take the job's secret away: its next capture makes another and draws anew. For a capture
    that gave no reference and told its owner which value the original did not render: what was
    told is then no part of any draw the job goes on to use."""
    (Path(job_dir) / product_contract.DIRECTORY / SECRET).unlink(missing_ok=True)


def _digest(block):
    """What a draw and a commitment are bound to beside the secret: the whole normalized block."""
    return hashlib.sha256(json.dumps(block, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).digest()


class _Source:
    """Numbers that follow from a key and a subject alone, and that nobody without the key can
    tell from random ones: HMAC-SHA256 of a counter. ``randrange`` is uniform (a word that would
    favour the small numbers is drawn again)."""

    def __init__(self, key, subject):
        self._key, self._subject, self._count = key, subject, 0

    def _word(self):
        self._count += 1
        return int.from_bytes(hmac.new(self._key, self._subject + self._count.to_bytes(8, "big"), "sha256").digest()[:16],
                              "big")

    def randrange(self, bound):
        if bound < 1 or bound > 1 << 120:
            raise ValueError("A space holds between one value and 2**120 values")
        limit = (1 << 128) - (1 << 128) % bound
        while True:
            word = self._word()
            if word < limit:
                return word % bound


def _own(block, value, drawn):
    """Whether the files ``value`` writes are none that a value of ``drawn`` writes: two values of
    one draw render into files of their own (``commands`` refuses two that do not)."""
    mine = command(block, value, PREFIX + "0")["outputs"]
    return not any(_collides(path, other) for taken in drawn
                   for other in command(block, taken, PREFIX + "0")["outputs"] for path in mine)


def draw(block, key):
    """The values of the block's space that the job with the secret ``key`` holds its candidates
    to beside the declared commands: at most ``samples`` of them, distinct, none of them ``seen``,
    none writing a file that one drawn before it writes, in the order they were drawn. The same
    block and the same secret give the same values, on every machine and in every process;
    another secret gives values that have nothing to do with them. [] for a block without a
    space, and fewer than ``samples`` where the space has no more values that qualify (a block
    the manifest's rules took leaves ``needed`` of them)."""
    space = block.get("space")
    if not space:
        return []
    source = _Source(_key(key), _DRAW + _digest(block))
    population, wanted, drawn = values(space), space["samples"], []
    count = len(population)
    for _ in range(TRIES * wanted):
        if len(drawn) == wanted:
            break
        value = population[source.randrange(count)]
        if value not in drawn and not seen(block, value) and _own(block, value, drawn):
            drawn.append(value)
    if len(drawn) < wanted and count <= SCAN:
        # Few are left that qualify (a list most of whose values the commands render): take them as they come,
        # from a place the same source chooses.
        start = source.randrange(count)
        for index in range(count):
            value = population[(start + index) % count]
            if len(drawn) < wanted and value not in drawn and not seen(block, value) and _own(block, value, drawn):
                drawn.append(value)
    return drawn


def commands(block, drawn):
    """The commands that render the values ``drawn`` (``draw``), in their order: ``hidden-1``,
    ``hidden-2``, ... (a number that a declared command's id already has is passed over).
    ValueError where two values would write one file (the space's outputs do not tell its
    values apart)."""
    taken, made, number = {item["id"] for item in block["commands"]}, [], 0
    for value in drawn:
        number += 1
        while PREFIX + str(number) in taken:
            number += 1
        made.append(command(block, value, PREFIX + str(number)))
    files = [path for item in made for path in item["outputs"]]
    if any(_collides(first, second) for index, first in enumerate(files) for second in files[index + 1:]):
        raise ValueError("Two values of the product's space write the same file: its outputs do not tell the "
                         "values apart")
    return made


def extended(block, drawn):
    """``block`` with the commands of the values ``drawn`` after its own: what a render of hidden
    values is given (a render takes its commands by their ids). A copy: the job's block is not
    changed, and this one is no manifest's and is never normalized."""
    made = copy.deepcopy(block)
    made["commands"] += commands(block, drawn)
    return made


def ids(block):
    """The ids of the hidden commands of a block that ``extended`` made, in their order."""
    return [item["id"] for item in block["commands"] if item.get("tier") == TIER]


def commitment(block, drawn, key):
    """A digest that binds the values ``drawn`` of ``block`` under the job's secret ``key``: the
    same for the same three, and without the secret no help in telling which values they are,
    however few the space holds (the secret is part of what is digested)."""
    told = json.dumps([str(value) + ":" + type(value).__name__ for value in drawn], separators=(",", ":"))
    return hmac.new(_key(key), _COMMIT + _digest(block) + told.encode(), "sha256").hexdigest()


def sealed(block, drawn, key):
    """What a job's sealed product contract holds of its draw (under ``space``): how many values
    were drawn, and the commitment to them. No value, no command line and no path."""
    return {"samples": len(drawn), "commitment": commitment(block, drawn, key)}


def opens(record, block, key):
    """Whether the values the job draws now (``draw`` with its secret ``key``) are the values its
    sealed contract committed to (``record``: what ``sealed`` gave): what is asked before a
    candidate is compared at them, so that a comparison is never of other values than the
    references are of (a block that changed, a secret that was replaced)."""
    if not isinstance(record, dict) or type(record.get("samples")) is not int or key is None:
        return False
    drawn = draw(block, key)
    return len(drawn) == record["samples"] and hmac.compare_digest(str(record.get("commitment")),
                                                                    commitment(block, drawn, key))


def kept(reference, built):
    """The reference of the hidden command ``built`` as the job's sealed contract keeps it
    (``reference``: as a declared command's is made, its outputs by their paths): how many
    renders it is of, and of each output, in the command's ORDER, the digests a candidate's is
    held to (KEPT). Nothing else: an output's path holds the value, and so may its picture's
    size, its number of frames, its bytes and the paths of its intermediate files. {} for a
    command without a reference."""
    if not reference:
        return {}
    return {"renders": reference["renders"],
            "outputs": [{key: copy.deepcopy(reference["outputs"][path][key]) for key in KEPT
                         if key in reference["outputs"][path]} for path in built["outputs"]]}


def read(record, built):
    """What ``kept`` wrote, as whatever compares a command reads a reference: the outputs by the
    paths of the hidden command ``built`` again, and no intermediate file to look at. {} where
    the record is none of this command (another number of outputs)."""
    if not isinstance(record, dict) or not isinstance(record.get("outputs"), list) \
            or len(record["outputs"]) != len(built["outputs"]):
        return {}
    return {**{key: copy.deepcopy(value) for key, value in record.items() if key != "outputs"},
            "outputs": dict(zip(built["outputs"], copy.deepcopy(record["outputs"]))), "intermediates": {}}


def _difference(found):
    """A hidden row's ``difference`` in numbers alone: where the streams differ (counts and frame
    numbers), how far, how a build ended. No output's path, no segment (a segment's place is the
    declared command's knowledge), no word of a compiler."""
    told = {"equal": found.get("equal") is True, "structure": len(found.get("structure") or ()),
            "streams": [{key: copy.deepcopy(entry[key]) for key in ("stream", "type", "units", "equal", "differs", "first",
                                                                     "timing") if key in entry}
                        for entry in found.get("streams") or () if isinstance(entry, dict)],
            "segments": [], "magnitude": {key: value for key, value in (found.get("magnitude") or {}).items()
                                          if isinstance(value, (int, float)) or value is None}}
    if isinstance(found.get("build"), dict):
        told["build"] = {"status": found["build"].get("status")}
    if isinstance(found.get("tolerance"), dict):
        told["within"] = all(isinstance(verdict, dict) and verdict.get("within") is True
                             for verdict in found["tolerance"].values())
    return told


def row(found):
    """A comparison's row of a hidden command as anybody but the verifier may read it: how it
    ended (ROW) and where its streams differ in numbers, never the command line, a path, the
    picture's size or the value. A row of a declared command is given as it is."""
    if not isinstance(found, dict) or found.get("tier") != TIER:
        return found
    told = {key: copy.deepcopy(found[key]) for key in ROW if key in found and key != "difference"}
    if isinstance(found.get("difference"), dict):
        told["difference"] = _difference(found["difference"])
    return told


def counted(rows):
    """How many hidden values a comparison held and how they ended ({"hidden": n, <status>: k,
    ...}), from its rows: what a result and a page say of them. An author's feedback says less
    (``differing``)."""
    statuses = [str(found.get("status")) for found in rows if isinstance(found, dict) and found.get("tier") == TIER]
    return {"hidden": len(statuses), **{status: statuses.count(status) for status in sorted(set(statuses))}}


# How a hidden command ends where the candidate did not hold the value: its film is another, its render failed,
# it was not built. A row that says nothing of the candidate (``not_compared``) is none of these.
NOT_HELD = ("different", "failed", "not_built")


def differing(rows):
    """How many hidden values the candidate of a comparison's ``rows`` did not hold (NOT_HELD),
    as one number: the one thing an author is told of them. Not how each ended, which stream or
    frame differs, or how many units the reference has: a candidate is given the value on its
    command line and decides what it renders there, so every figure of a hidden row beyond this
    count is a letter it could write to its next author. 0 where the rows hold no hidden one."""
    return sum(1 for found in rows if isinstance(found, dict) and found.get("tier") == TIER
               and found.get("status") in NOT_HELD)


def named(text, block, drawn):
    """What of the values ``drawn`` the text ``text`` gives away: the output paths and the
    arguments of their commands that no declared command or the space's own declaration holds,
    as far as they stand in it as words of their own (a ``96`` inside ``out/film-96.mp4`` is the
    path's, not a second find); [] where it names none. For a test of what an author reads: a
    number that stands there for another reason is found too, and its reader decides."""
    plain = set(block["space"]["argv"]) | set(block["space"]["outputs"])
    plain |= {item for found in block["commands"] for item in [*found["argv"], *found["outputs"]]}
    telling = {item for found in commands(block, drawn) for item in [*found["outputs"], *found["argv"]]
               if item and item not in plain}
    return sorted(item for item in telling
                  if re.search(r"(?<![\w./-])" + re.escape(item) + r"(?![\w/-]|\.\w)", text))
