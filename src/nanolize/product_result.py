# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""What the delivery of a product job says of its product: the result's ``product`` block, its size
and its sentences.

A product job's contract is what the commands its manifest declares render (job_tools.acceptance).
Its delivery says, command by command, what the delivered code rendered beside the original, how
the code became smaller unit by unit, and what was not held. The functions here are plain: they
read the records a delivery passes in and nothing else, run nothing and write nothing. Two read the
files of a tree and nothing of a job: count, the ruler a product job's size is measured with, and
counted, the tokens of some files by it.

- ``observations``: the comparisons of the job's renders on the delivered code, oldest first
  (acceptance.product_observations; compare_product's observation);
- ``contract``: the job's sealed product contract (``product/contract.json`` of the job: what its
  film is held to, the match, each command's reference with its frames, audio units and picture
  size, the need set, the original's jitter), None where the job has none;
- ``units``: the units the code was reduced in (``product/units.json`` of the job), None without;
- ``original`` and ``measurement``: the two sides of the product's own measurement
  (acceptance.product_measurement: the original's files and the delivered code's, every text file
  counted by one ruler, no kind of file left out), None where the code was not measured;
- ``history``: the job's operations, for the changes that were put back (revert_product_changes)
  and for the layer of repeated passages (passages);
- ``coverage``: what the job kept of the lines that never ran in a render of the original that counted
  them (``product/coverage.json`` of the job), None where it kept nothing.

Everything a result says is a count, a number, an enum, an id or a path below the tree. A digest of
a reference, a fingerprint, a command's arguments or its environment never enter it, whatever the
records hold: each value is taken by name and by type (a measured difference by the names of
MEASURES alone), and a number the records do not hold is None, never a zero.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from decimal import Decimal
from pathlib import Path, PurePosixPath

KIND = "video"
MATCHES = ("exact", "tolerance", "visual")
# What a comparison's row says of a command. The ONE list of them: compare_product writes its rows by it
# (job_tools.product.STATUSES is this tuple), so that a row it can write is a row acceptance can read.
STATUSES = ("identical", "within_tolerance", "within_bounds", "different", "not_built", "failed", "not_compared")
# The statuses that hold the product, by how the sealed contract compares two renders. Every other status of a
# row that compared a command (different, not_built, failed; within_tolerance or within_bounds under a match
# that is not theirs) fails it.
HELD = {"exact": ("identical",), "tolerance": ("identical", "within_tolerance"), "visual": ("identical", "within_bounds")}
# What a visual verdict measures of the pictures an encoder reads, in the order a result names them, each with
# what it is: levels of 8 bits, but for the pixels that are far, a percent of a picture's pixels.
VISUAL = (("largest_block", "the largest mean difference of a 16 by 16 block of a picture, in levels of 256"),
          ("mean_block", "the mean of the differences of a picture's 16 by 16 blocks, in levels of 256"),
          ("mean_pixel", "the mean difference of a picture's pixels, in levels of 256"),
          ("far_pixels", "the percent of a picture's pixels that differ by 8 levels or more"),
          ("flicker", "the largest 16 by 16 block of what the difference changes by from one picture to the next, in "
                      "levels of 256"))
# The tier of a command the job drew at the freeze (product_space): no author saw it, and nothing of it but its
# id, its tier and how its comparison ended is ever told.
HIDDEN = "hidden"
TIERS = ("probe", "full", HIDDEN)
# What a tolerance verdict measures at most (product_tolerance.judge's ``largest``), each among the original's own
# renders and for the candidate from its nearest original: the pairs of one measure a result may set side by side.
FIGURES = ("mean", "step", "rms", "peak")
STATES = ("reduced", "changed", "unchanged", "reverted")
REVERT = "revert_product_changes"  # the job tool that puts a unit's changes back
# The steps of the layer of repeated passages (job_tools.product_shared: FIND, SETTLE; a test holds the names
# together), and what the result says became of a group of it.
FIND, SETTLE = "find_repeated_passages", "settle_repeated_passages"
GROUP_STATES = ("kept", "reverted", "unchanged")
DIRECTORIES = 40   # the directories a result names for the files that were left out, the largest first
# The numbers a result keeps of a measured difference (the original's jitter, a candidate's magnitude), by name.
MEASURES = ("renders", "frames", "frames_differing", "audio_units", "audio_units_differing", "largest_block_mean",
            "largest_pixel_step", "largest_sound_rms", "largest_sound_peak", "largest_mean", "largest_step")
_COMMAND = re.compile(r"[a-z0-9][a-z0-9-]{0,39}\Z")
_UNIT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}\Z")
_PICTURE = re.compile(r"[1-9][0-9]{0,4}x[1-9][0-9]{0,4}\Z")


def _count(value):
    return value if type(value) is int and value >= 0 else None


def _number(value):
    return value if type(value) in (int, float) and math.isfinite(value) and value >= 0 else None


def _numbers(value):
    """The numbers of a record of measured differences, by the names of MEASURES: nothing else of it."""
    if not isinstance(value, dict):
        return {}
    kept = {key: _number(value.get(key)) for key in MEASURES}
    return {key: item for key, item in kept.items() if item is not None}


def _below(name):
    """Whether ``name`` is a path below the tree, as the job's records name a file."""
    if not isinstance(name, str) or not name or "\\" in name or "\0" in name:
        return False
    path = PurePosixPath(name)
    return not path.is_absolute() and ".." not in path.parts and str(path) == name


def _entry(table, name):
    """The entry of ``name`` in a record that is a mapping by id."""
    found = table.get(name) if isinstance(table, dict) else None
    return found if isinstance(found, dict) else {}


def sealed_match(contract):
    """How the job's sealed contract says two renders are compared, or None for a record that says
    none, and for one whose record of what the film is held to cannot be read or does not go with
    that match (acceptance): a contract that says two things is no sealed contract, and what reads
    the match here (rows, and acceptance.product_sealed for a job's evidence) then has none."""
    match = contract.get("match") if isinstance(contract, dict) else None
    return match if isinstance(match, str) and match in MATCHES and acceptance(contract) is not None else None


def acceptance(contract):
    """What the job's sealed contract says its film is held to (product_contract.acceptance): what
    was asked, the mode, in visual mode the version of the bounds and where they are measured, and
    the code of why a visual acceptance that was asked is not used. None for a record that cannot
    be read (no contract, or one that says two things): such a contract has no sealed match
    either (sealed_match), so no comparison is evidence under it."""
    from . import product_contract
    try:
        return product_contract.acceptance(contract)
    except ValueError:
        return None


def hidden(contract):
    """The ids of the hidden commands the job's sealed contract holds a reference of (``hidden.commands`` of it),
    in the order of their numbers; none for a contract without hidden values."""
    held = contract.get("hidden") if isinstance(contract, dict) else None
    listed = held.get("commands") if isinstance(held, dict) else None
    names = [name for name in listed if isinstance(name, str) and _COMMAND.match(name)] if isinstance(listed, dict) else []
    return sorted(names, key=lambda name: (len(name), name))


def hidden_values(contract):
    """How many hidden values a job is held to: the hidden commands its sealed contract holds (hidden), which
    is 0 where the job's space left none to draw; None for a job whose manifest declares no space (its
    contract has no ``hidden``)."""
    held = contract.get("hidden") if isinstance(contract, dict) else None
    return len(hidden(contract)) if isinstance(held, dict) else None


def declared(block, hidden_ids=()):
    """Every command a product job's candidate is held to, as [(id, tier)]: the commands of ``block`` in its
    order (each ``probe`` or ``full``), then the hidden ones the job drew (``hidden_ids``: hidden)."""
    listed = [(command["id"], command.get("tier") if command.get("tier") in TIERS[:2] else None)
              for command in block.get("commands") or []
              if isinstance(command, dict) and isinstance(command.get("id"), str) and _COMMAND.match(command["id"])]
    named = {name for name, _ in listed}
    return listed + [(name, HIDDEN) for name in hidden_ids if name not in named]


def rows(block, observations, sealed=None, hidden_ids=()):
    """What the comparisons of a product job's renders say of each declared command on one code:
    (the match; {command id: the newest row that compared it}; {command id: the status of every row
    that compared it, oldest first}; {command id: which of ``observations`` its newest row is of}).

    ``sealed``: the match of the job's sealed contract (sealed_match). It decides: a comparison that
    states another, or none, was not made under the contract and is no evidence, and without a
    readable sealed match (None) nothing is evidence: the match is None and no command has a row.
    The newest row of a command decides. A row that says ``not_compared`` compared nothing (the
    verifier could not render or measure: never the candidate's doing) and leaves the earlier rows
    standing. A row whose status this code does not know is never skipped: whatever it means, the
    newest thing said of the command cannot be read, so the command has no row any more, and no
    earlier pass stands. An observation or a row of another shape than a comparison's is no
    evidence and never an error."""
    known = {name for name, _ in declared(block, hidden_ids)}
    newest, seen, origin = {}, {}, {}
    if sealed not in MATCHES:
        return None, newest, seen, origin
    for index, observation in enumerate(observations or []):
        if not isinstance(observation, dict) or observation.get("match") != sealed:
            continue
        listed = observation.get("commands")
        for row in listed if isinstance(listed, list) else []:
            if not isinstance(row, dict) or not isinstance(row.get("id"), str) or row["id"] not in known:
                continue
            status = row.get("status")
            if status == "not_compared":
                continue
            if not isinstance(status, str) or status not in STATUSES:
                newest.pop(row["id"], None)
                origin.pop(row["id"], None)
                continue
            newest[row["id"]] = row
            seen.setdefault(row["id"], []).append(status)
            origin[row["id"]] = index
    return sealed, newest, seen, origin


def _differing(row):
    """How many video frames and audio units of a compared command differ, from the comparison's
    own report of it ({"frames": n, "audio_units": n}; a key is absent where the report has no such
    stream)."""
    counted = Counter()
    difference = row.get("difference") if isinstance(row.get("difference"), dict) else {}
    for stream in difference.get("streams") or []:
        units = stream.get("units") if isinstance(stream, dict) else None
        if (isinstance(units, list) and len(units) == 2 and _count(units[0]) is not None and _count(units[1]) is not None
                and _count(stream.get("equal")) is not None and stream.get("type") in ("video", "audio")):
            # Of the longer of the two: a frame the other render does not have differs too.
            counted["frames" if stream["type"] == "video" else "audio_units"] += max(max(units) - stream["equal"], 0)
    return counted


def commands(block, found, contract=None, hidden_ids=()):
    """One row for each declared command (declared): its id and tier, what the newest comparison of
    it on the delivered code says (``not_compared`` without one) and whether the bytes of its outputs
    were equal; of a command of the block also the seconds the candidate's render took, how many
    video frames and audio units its reference has and the picture size (from the comparison's row,
    else from the command's reference in the sealed contract; None where neither says) and how many
    output files it declares. Of a hidden command none of these five is said: each can give its
    value away (a render's seconds grow with what it renders)."""
    listed, sealed = [], contract if isinstance(contract, dict) else {}
    outputs = {command.get("id"): len(command.get("outputs") or []) for command in block.get("commands") or []
               if isinstance(command, dict) and isinstance(command.get("id"), str)}
    for name, tier in declared(block, hidden_ids):
        row = found.get(name) or {}
        # The sealed contract keeps a command's counts with its reference (beside the digests, which are not read).
        reference = _entry(_entry(sealed.get("commands"), name), "reference")

        def stated(key, read):
            if tier == HIDDEN:
                return None
            return read(row.get(key)) if read(row.get(key)) is not None else read(reference.get(key))
        picture = stated("picture", lambda value: value if isinstance(value, str) and _PICTURE.match(value) else None)
        listed.append({"id": name, "tier": tier,
                       "status": row.get("status", "not_compared"),  # a row has one of STATUSES (rows)
                       "bytes_equal": row.get("bytes_equal") if isinstance(row.get("bytes_equal"), bool) else None,
                       "frames": stated("frames", _count), "audio_units": stated("audio_units", _count),
                       "seconds": None if tier == HIDDEN else _number(row.get("seconds")), "picture": picture,
                       "outputs": None if tier == HIDDEN else outputs.get(name, 0)})
    return listed


def tolerance(match, found):
    """What a pass within tolerance was held to, in the figures of the verdicts themselves: None in exact
    mode and where no command's newest row is within tolerance (every render identical: no tolerance was
    used), else ``{"factor", "commands", "original": {...}, "candidate": {...}}``: how many times the
    original's own difference a candidate's may be, how many commands passed within it, and of each
    measure of FIGURES the largest difference among the original's own renders and the largest of the
    delivered code's render from its nearest original, over those commands (``difference.tolerance`` of
    their rows: one verdict an output, each with ``largest``). The two sides of one measure are a pair;
    a measure a verdict does not hold is absent. Numbers only, and no path of an output."""
    within = [row for row in found.values() if row.get("status") == "within_tolerance"]
    if match != "tolerance" or not within:
        return None
    from .product_tolerance import FACTOR
    largest = {"original": {}, "candidate": {}}
    for row in within:
        difference = row.get("difference") if isinstance(row.get("difference"), dict) else {}
        verdicts = difference.get("tolerance") if isinstance(difference.get("tolerance"), dict) else {}
        for verdict in verdicts.values():
            said = verdict.get("largest") if isinstance(verdict, dict) and isinstance(verdict.get("largest"), dict) else {}
            for side, kept in largest.items():
                numbers = said.get(side) if isinstance(said.get(side), dict) else {}
                for key in FIGURES:
                    value = _number(numbers.get(key))
                    if value is not None:
                        kept[key] = max(kept.get(key, value), value)
    return {"factor": FACTOR, "commands": len(within), **largest}


def visual(match, found, accepted=None, hidden_ids=()):
    """What a pass within the bounds used of them: None unless the match is visual and a command's
    newest row is within the bounds (every render identical: no bound was used), else ``{"bounds",
    "commands", "share", "worst", "command", "figures": {name: {"reading", "bound", "share",
    "command", "widened"}}}``: the version of
    the bounds (``accepted``: the sealed record, acceptance; None where it names none), how many
    commands passed within them, and of each figure of VISUAL the reading that used the largest
    share of its bound over those commands' outputs, with that bound and that share, the id of
    the command it was read in (``command``: a job with a quick command reads two films, and a
    share is of one of them; the block's own ``command`` is the one of ``worst``; None where
    that is a hidden command, ``hidden_ids``: no reading is said to be a hidden command's) and whether
    that bound is the wider one (``widened``: the verdict's figure carries ``own``,
    product_visual.judge: the output is held to FACTOR times what the original's own renders
    differ by, which is more than the version's bound)
    (``difference.visual`` of their rows: one verdict an output, each with ``figures``). ``share`` is
    the largest of those shares and ``worst`` its figure. A figure no verdict holds whole is absent.
    A figure that an output was measured by and not held to (its entry carries ``unheld``:
    product_visual.judge) used no bound there, and that entry is left out.
    Numbers only, and no path of an output."""
    within = [row for row in found.values() if row.get("status") == "within_bounds"]
    if match != "visual" or not within:
        return None
    figures = {}
    for row in within:
        difference = row.get("difference") if isinstance(row.get("difference"), dict) else {}
        verdicts = difference.get("visual") if isinstance(difference.get("visual"), dict) else {}
        for verdict in verdicts.values():
            said = verdict.get("figures") if isinstance(verdict, dict) and isinstance(verdict.get("figures"), dict) else {}
            for name, _ in VISUAL:
                entry = said.get(name) if isinstance(said.get(name), dict) else {}
                if entry.get("unheld"):
                    continue
                kept = {key: _number(entry.get(key)) for key in ("reading", "bound", "share")}
                if None not in kept.values() and (name not in figures or kept["share"] > figures[name]["share"]):
                    figures[name] = {**kept, "command": None if row.get("id") in hidden_ids else row.get("id"),
                                     "widened": "own" in entry}
    figures = {name: figures[name] for name, _ in VISUAL if name in figures}
    worst = max(figures, key=lambda name: figures[name]["share"], default=None)
    version = accepted.get("bounds") if isinstance(accepted, dict) else None
    return {"bounds": version if type(version) is int and version >= 1 else None, "commands": len(within),
            "share": figures[worst]["share"] if worst else None, "worst": worst,
            "command": figures[worst]["command"] if worst else None, "figures": figures}


def widened(contract):
    """Which declared commands the sealed ``contract`` holds to a bound wider than its version's
    own, and in which figures: ``{command id: [names of VISUAL, in its order]}``, a command with
    none is absent; {} for a contract that seals no limits (a job that does not compare visually).
    Of the declared commands alone (``commands`` of the contract): a hidden command's reference is
    sealed beside them (``hidden.commands``) and is not read, so no hidden command is named.

    The freeze seals for each output of a command the bound of each figure
    (``commands[id].reference.visual[output].limits[name]``: ``bound``, the version's ``fixed`` one
    and the original's ``own`` reading): the bound is the wider of the fixed one and
    product_visual.FACTOR times what the original's own renders of that output differ by. Where it
    is the wider one, "within the bounds of version N" is not what the output was held to. A figure
    the output is measured by and not held to (its limit carries a code of product_visual.UNHELD as
    ``unheld``: a quick command's flicker) was held to no bound, and is none of them."""
    from .product_visual import UNHELD
    found = {}
    sealed = contract.get("commands") if isinstance(contract, dict) and isinstance(contract.get("commands"), dict) else {}
    for name, command in sealed.items():
        reference = command.get("reference") if isinstance(command, dict) and isinstance(command.get("reference"), dict) else {}
        outputs = reference.get("visual") if isinstance(reference.get("visual"), dict) else {}
        wider = set()
        for entry in outputs.values():
            limits = entry.get("limits") if isinstance(entry, dict) and isinstance(entry.get("limits"), dict) else {}
            wider.update(figure for figure, limit in limits.items() if isinstance(limit, dict)
                         and None not in (_number(limit.get("bound")), _number(limit.get("fixed")))
                         and limit["bound"] > limit["fixed"]
                         and not (isinstance(limit.get("unheld"), str) and limit["unheld"] in UNHELD))
        if wider and isinstance(name, str):
            found[name] = [figure for figure, _ in VISUAL if figure in wider]
    return found


def read_from(block, observations, sealed=None, hidden_ids=()):
    """Which of ``observations`` the verdicts of the declared commands were read from: the indexes of
    those that hold a command's newest row, in order."""
    return sorted(set(rows(block, observations, sealed, hidden_ids)[3].values()))


def original_jitter(match, contract):
    """What the original's own renders differed by, where the contract was sealed with a tolerance:
    the numbers of the freeze's record of it (``jitter`` of the sealed contract). None in exact
    mode and where the contract holds no such record."""
    if match != "tolerance" or not isinstance(contract, dict):
        return None
    return _numbers(contract.get("jitter")) or None


def candidate_difference(found):
    """What the delivered code's renders differ from the reference by, over the commands whose
    newest comparison is not identical: how many such commands, how many frames and audio units
    differ, and the largest of each number the comparisons measured (``magnitude``). None where
    every compared command is identical."""
    differing = [row for row in found.values() if row.get("status") in ("within_tolerance", "within_bounds", "different")]
    if not differing:
        return None
    counted, largest = Counter(), {}
    for row in differing:
        counted.update(_differing(row))
        difference = row.get("difference") if isinstance(row.get("difference"), dict) else {}
        for key, value in _numbers(difference.get("magnitude")).items():
            largest[key] = max(largest.get(key, value), value)
    return {"commands": len(differing),
            **({"frames_differing": counted["frames"]} if "frames" in counted else {}),
            **({"audio_units_differing": counted["audio_units"]} if "audio_units" in counted else {}),
            **{key: value for key, value in sorted(largest.items()) if key not in ("commands", "frames_differing",
                                                                                 "audio_units_differing")}}


# How much text one count reads of a tree, in bytes: a text file beyond it is not counted.
TEXT_ROOM = 32 * 1024 * 1024


def count(root, names, first=None):
    """The product's ruler on one tree: {"inventory": {name: {"tokens", "sha256", "bytes"}}, "excluded_files":
    {name: {"category", ...}}, "total_tokens", "complete", "whole"} for the files ``names`` of the tree ``root``.
    One side of a product job's measurement (acceptance.product_measurement), and what counted says of some files.

    Every file that is text (UTF-8 without a NUL) is counted by the pinned tokenizer, whatever kind of file it
    is. What holds no text counts nothing and is said: a file that is none (``not_text``: a film, a picture; it
    is hashed block by block and never held whole), a directory Git names, and a symbolic link (``link``: what
    it leads to is counted where it is). A file that is missing, cannot be read, lies outside the tree, grew
    while it was read or holds more text than the count still reads (TEXT_ROOM) was not counted
    (``unmeasured``). ``first`` names the files a size is read from (None: every file): they are read first,
    ``complete`` says that each of them was counted, and ``whole`` that every file was."""
    import hashlib
    import os
    from .code_size import _hashed_text, _tokenizer
    root, names, encoder = Path(root), set(names), _tokenizer()
    base, decisive = root.resolve(), names if first is None else names & set(first)
    inventory, excluded, room, complete, whole = {}, {}, TEXT_ROOM, True, True
    for name in [*sorted(decisive), *sorted(names - decisive)]:
        path, found = root / name, None
        try:
            if not path.parent.resolve().is_relative_to(base):
                raise OSError("outside the tree")
            if path.is_symlink():
                link = hashlib.sha256(b"symlink\0" + os.fsencode(os.readlink(path))).hexdigest()
                excluded[name] = {"category": "link", "tokens": 0, "sha256": link}
                continue
            if path.is_dir():
                excluded[name] = {"category": "not_text", "tokens": 0}
                continue
            with path.open("rb") as stream:
                size = os.fstat(stream.fileno()).st_size
                read, digest, binary, data = _hashed_text(stream, b"", size, size <= room)
            if read <= size and (binary is not None or len(data) == read):
                found = (read, digest, binary, data)
        except OSError:
            pass
        if found is None:
            excluded[name], whole = {"category": "unmeasured"}, False
            complete = complete and name not in decisive
        elif found[2] is not None:
            excluded[name] = {"category": "not_text", "tokens": 0, "sha256": found[1], "bytes": found[0]}
        else:
            room -= found[0]
            inventory[name] = {"tokens": len(encoder.encode_ordinary(found[3].decode("utf-8"))), "sha256": found[1],
                               "bytes": found[0]}
    return {"inventory": inventory, "excluded_files": excluded, "complete": complete, "whole": whole,
            "total_tokens": sum(entry["tokens"] for entry in inventory.values())}


def counted(root, files):
    """{path: tokens} for the files ``files`` of the tree ``root``, by the ruler a product job's size is
    measured with (count): the tokens of a file that is text, whatever kind of file it is; 0 for what
    holds no text (a picture, a link, a directory); None for a file that was not counted (missing,
    unreadable, outside the tree, more text than TEXT_ROOM). It needs no job: what is said of a unit
    before a delivery (the units' record, a trial's answer) is by it what the delivery's result says of
    the same files, where the plan's measure leaves kinds of files out."""
    side = count(root, files)
    table = {**side["excluded_files"], **side["inventory"]}
    return {name: table[name].get("tokens") for name in sorted(table)}


def _files(measurement):
    """{path: its entry} of a measurement of a tree: the files it counted and those it left out."""
    if not isinstance(measurement, dict):
        return None
    return {**(measurement.get("excluded_files") or {}), **(measurement.get("inventory") or {})}


def layer_reverts(history):
    """The places in ``history`` of the reverts that are the layer of repeated passages' own, and so no
    unit's change put back: the ONE rule of it, which the delivery's rows (_reverted) and the run page's
    unit states read. The order lays a group's change and puts it back with the tool that puts a unit's
    changes back, and a group's files are several units'. The layer's own are: a revert that names a
    group the job found as its ``unit``, whenever it ran; and one that names no unit while the layer is
    open (after the find that named groups, before the settle that ends it), when no unit's author was
    called yet. A first candidate that is laid again ends what was found on the one before it."""
    groups, opened, places = set(), False, set()
    for place, op in enumerate(history or ()):
        if op.get("status") != "ok" or op.get("kind", "op") != "op":
            continue
        tool = op.get("tool")
        result, params = (op.get(key) if isinstance(op.get(key), dict) else {} for key in ("result", "params"))
        if tool == "start_from_original" and result.get("candidate_id"):
            groups, opened = set(), False
        elif tool == FIND and isinstance(result.get("groups"), list) and result["groups"]:
            groups = {item["id"] for item in result["groups"] if isinstance(item, dict) and isinstance(item.get("id"), str)}
            opened = True
        elif tool == SETTLE and result.get("outcome") == "done":
            opened = False
        elif tool == REVERT:
            named = {source["unit"] for source in (result, params) if isinstance(source.get("unit"), str)}
            if named & groups or opened and not named:
                places.add(place)
    return places


def _reverted(history):
    """What the job put back of its units, from its operations that returned: (the files named, the
    units named without a list of files). A revert of the layer of repeated passages is none of them
    (layer_reverts)."""
    files, whole, layers = set(), set(), layer_reverts(history)
    for place, op in enumerate(history or ()):
        if op.get("tool") != REVERT or op.get("status") != "ok" or place in layers:
            continue
        result, params = op.get("result") or {}, op.get("params") or {}
        named = next((source["files"] for source in (result, params) if isinstance(source.get("files"), list)), None)
        if named is not None:
            files.update(name for name in named if isinstance(name, str))
        else:
            whole.update(source["unit"] for source in (result, params) if isinstance(source.get("unit"), str))
    return files, whole


def units(listed, original, measurement, history=(), level=None):
    """One row for each unit the code was reduced in: its tokens in the original and in the
    delivered code, its state and how many of its files were put back.

    ``level``: which of the original's files the job's first candidate was laid down with (``narrow``:
    the files a render read; ``wide``; ``all``; None where the job's record does not say). A unit
    owns the files of the wide set, and names under ``wide`` those the narrow set lacks. A job that
    started narrow never held them: they are no part of what the unit was reduced from, so they
    count nothing in its original size and their absence is no reduction. At every other level, and
    for a unit that names no such files, every file of the unit counts.

    A unit whose files are not all the original's any more (one changed or gone) is ``reduced``
    where its tokens are fewer than the original's, and ``changed`` where they are not (it grew or
    kept its size, or a changed file could not be counted): nothing that did not become smaller is
    called reduced. It is ``reverted`` when all of its files are the original's and the job put
    changes of it back (a group of repeated passages that was laid or put back is no change of a
    unit: layer_reverts), and ``unchanged`` otherwise. A file with the original's bytes counts the original's tokens; a file
    that is gone counts none. Tokens are None where a measurement does not hold them (the delivered
    code was not measured, or a changed file could not be measured), the state is None without a
    measurement of the delivered code, and ``reverted_files`` is None for a unit that was put back
    whole by an operation that names no files."""
    before, after = _files(original) or {}, _files((measurement or {}).get("code"))
    put_back, whole = _reverted(history)
    table = []
    for unit in listed if isinstance(listed, list) else []:
        if not isinstance(unit, dict) or not isinstance(unit.get("id"), str) or not _UNIT.match(unit["id"]):
            continue
        never = set(unit.get("wide") or []) if level == "narrow" and isinstance(unit.get("wide"), list) else set()
        files = [name for name in unit.get("files") or [] if _below(name) and name not in never]
        original_tokens = sum(before[name].get("tokens") or 0 for name in files if name in before)
        tokens, changed = (0, False) if after is not None else (None, None)
        for name in files if after is not None else ():
            was, now = before.get(name), after.get(name)
            if now is None:  # gone from the delivered code
                changed = changed or was is not None
            elif was is not None and now.get("sha256") == was.get("sha256"):
                tokens = None if tokens is None else tokens + (was.get("tokens") or 0)
            else:
                changed = True
                tokens = None if tokens is None or "tokens" not in now else tokens + now["tokens"]
        back = sorted(set(files) & put_back)
        touched = bool(back) or unit["id"] in whole
        table.append({"id": unit["id"], "original_tokens": original_tokens, "tokens": tokens,
                      "state": (None if changed is None else "reverted" if not changed and touched else "unchanged" if not changed
                                else "reduced" if tokens is not None and tokens < original_tokens else "changed"),
                      "reverted_files": len(back) if back or unit["id"] not in whole else None})
    return table


def _pair(value):
    """{"before": a count, "after": a count} of a record of two counts, or None."""
    if not isinstance(value, dict) or None in (_count(value.get("before")), _count(value.get("after"))):
        return None
    return {"before": value["before"], "after": value["after"]}


def passages(history):
    """What became of the passages that files of several units repeat (job_tools.product_shared), from
    the job's operations that returned: None for a job that never looked for them, else the counts
    of the find (``characters`` of the units' files, ``repeated`` of them standing in such passages,
    ``saves``, what one copy of each would save at most, ``left_out``, the passages no group took)
    and one row for each group of files that share them: its id, its units with the ``host`` (the
    unit its new ``file`` counts for), its files, its ``repairs`` (the calls of its author after the
    first: two at most in the job's own order) and its ``state``. A group is ``kept`` where the job
    holds its author's change, ``reverted`` where the job put its change back (it altered the
    product and no repair helped; also at the delivered size, after the layer was settled) and
    ``unchanged`` where its files are as they were found (its author changed nothing, or what it
    handed in was refused); the state is None while the layer is not settled (``settled`` False; a
    job that found no group has nothing to settle, and ``settled`` is True). ``tokens`` counts the
    groups' files with their new files before and after the layer, a group's ``tokens`` its own (one
    that was put back counts what it counted before); None where the job did not count them.
    ``found``, ``kept``, ``reverted``, ``unchanged`` and ``sent_back`` (the groups with a repair)
    count the rows. A first candidate that is laid again ends what was found on the one before it.

    After the settle the order lays a group's change alone, from the candidate the settle ran on,
    where the delivered size differs, and puts it back to another where it alters the product:
    both are reverts that name the group, told apart by the candidate they bring its files to."""
    found, settled, repairs, back, gone = None, None, Counter(), set(), set()
    for op in history or ():
        if op.get("status") != "ok" or op.get("kind", "op") != "op":
            continue
        tool = op.get("tool")
        result, params = (op.get(key) if isinstance(op.get(key), dict) else {} for key in ("result", "params"))
        if tool == "start_from_original" and result.get("candidate_id"):
            found, settled, repairs, back, gone = None, None, Counter(), set(), set()
        elif tool == FIND:
            found, settled, repairs, back, gone = result, None, Counter(), set(), set()
        elif tool == SETTLE and found is not None and result.get("outcome") == "done":
            settled = result
        elif tool == "run_agent" and params.get("role") == "repair" and isinstance(params.get("passages"), str):
            repairs[params["passages"]] += 1
        elif tool == REVERT:
            names = {source["unit"] for source in (result, params) if isinstance(source.get("unit"), str)}
            if settled is None:
                back.update(names)
            elif (result.get("reverted_to") or params.get("candidate_id")) == settled.get("candidate"):
                gone.difference_update(names)
            else:
                gone.update(names)
    if found is None:
        return None
    kept = {name for name in settled.get("kept") if isinstance(name, str)} if settled and isinstance(settled.get("kept"), list) else set()
    counts = settled.get("group_tokens") if settled and isinstance(settled.get("group_tokens"), dict) else {}
    rows = []
    for item in found.get("groups") if isinstance(found.get("groups"), list) else ():
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not _UNIT.match(item["id"]):
            continue
        name, count = item["id"], _pair(counts.get(item["id"]))
        if count and name in gone:
            count = {**count, "after": count["before"]}
        rows.append({
            "id": name,
            "units": [unit for unit in item.get("units") or () if isinstance(unit, str) and _UNIT.match(unit)],
            "host": item["host"] if isinstance(item.get("host"), str) and _UNIT.match(item["host"]) else None,
            "file": item["file"] if _below(item.get("file")) else None,
            "files": [path for path in item.get("files") or () if _below(path)],
            "repeated": _count(item.get("repeated")), "saves": _count(item.get("saves")),
            "state": (None if settled is None else "kept" if name in kept and name not in gone
                      else "reverted" if name in back or name in gone else "unchanged"),
            "repairs": repairs[name], "tokens": count})
    states = Counter(row["state"] for row in rows)
    tokens = _pair(settled.get("tokens")) if settled else None
    if tokens and gone and all(row["tokens"] for row in rows):
        tokens = {key: sum(row["tokens"][key] for row in rows) for key in ("before", "after")}
    return {"found": len(rows), **{state: states[state] for state in GROUP_STATES},
            "sent_back": sum(1 for row in rows if row["repairs"]), "settled": settled is not None or not rows,
            **{key: _count(found.get(key)) for key in ("characters", "repeated", "saves", "left_out")},
            "tokens": tokens, "groups": rows}


def left_out(contract, original, measurement):
    """The files of the original that the delivery does not hold because no declared command read
    them: those outside the sealed need set that the delivered code does not have (a job that
    widened its need set delivers them, and they are not left out): how many, and how many by top
    directory (``.`` for a file at the top), the DIRECTORIES largest. The count is None where the
    job's records do not say (no sealed need set, no measurement of the original or of the
    delivered code)."""
    need = contract.get("need") if isinstance(contract, dict) else None
    files, held = _files(original), _files((measurement or {}).get("code"))
    if not isinstance(need, list) or files is None or held is None:
        return {"files": None, "by_directory": {}}
    needed = set(name for name in need if isinstance(name, str))
    out = [name for name in files if _below(name) and name not in needed and name not in held]
    by = Counter(PurePosixPath(name).parts[0] if len(PurePosixPath(name).parts) > 1 else "." for name in out)
    return {"files": len(out), "by_directory": dict(sorted(by.items(), key=lambda item: (-item[1], item[0]))[:DIRECTORIES])}


def sizes(contract, original, measurement, rows=None, level=None):
    """The code's size in tokens by ONE ruler for both sides: the files the job reduces, in the original
    (``need_tokens``) and in the delivered code, plus the files the delivery holds that the original does
    not have (``delivered_tokens``: with ``new_files`` and ``new_tokens``, which belong to no unit); and
    the whole original (``original_tokens``). The files the job reduces are the units' (``rows``: units'
    answer for them, at the job's ``level``), so the two numbers are the sums of the units' and the
    delivered one adds the new files; without a list of units they are the sealed need set's. A file
    is counted whatever kind it is: a document, an example or a build file a render reads is the
    product's source. Each number is None where no record says it: the original or the delivered
    code was not measured, a changed file could not be counted, or (the whole original's) a file of
    it was not."""
    files, held = _files(original), _files((measurement or {}).get("code"))
    code = (measurement or {}).get("code") or {}
    new = [name for name in code.get("inventory") or {} if name not in files] if files is not None and held is not None else None
    new_tokens = None if new is None else sum(code["inventory"][name].get("tokens") or 0 for name in new)
    if rows:
        need_tokens = None if files is None else sum(row["original_tokens"] for row in rows)
        kept = None if any(row["tokens"] is None for row in rows) else sum(row["tokens"] for row in rows)
    else:
        need = contract.get("need") if isinstance(contract, dict) else None
        listed = [{"id": "need", "files": need}] if isinstance(need, list) and files is not None else []
        counted = units(listed, original, measurement, level=level)
        need_tokens = counted[0]["original_tokens"] if counted else None
        kept = counted[0]["tokens"] if counted else None
    whole = isinstance(original, dict) and original.get("whole") is not False
    return {"original_tokens": _count(original.get("total_tokens")) if whole else None, "need_tokens": need_tokens,
            "delivered_tokens": None if kept is None or new_tokens is None else kept + new_tokens,
            "new_files": None if new is None else len(new), "new_tokens": new_tokens}


def not_held(match, out, accepted=None, pictures=None, wider=None):
    """What the delivery does not claim, in sentences: the product was held, nothing beside it.

    ``accepted``: the sealed record of what the film is held to (acceptance). ``pictures``: the
    picture size of each declared command (None for one whose size is not on record), for a job
    that was held to no value of a parameter but the declared commands' own (its manifest declares
    no space); None for a job with a space, and where the caller does not say. Such a job's
    delivery says that nothing but its declared commands was rendered: of one command, at its size
    and at no other size, length or argument; of several, which may differ in any of the three (a
    probe that renders a sample of the frames at the film's size), by those commands alone, with
    the sizes on record and how many commands have none. ``wider``: the commands a visual job held
    to a bound wider than its version's own, each with those figures (widened); the sentence on
    the bounds then says so of them, by name."""
    said = ["Only the declared commands were rendered and compared: what the project does beside them was not held.",
            "The renders were compared on one kind of machine, the one the reference was rendered on: a render on "
            "other hardware was not compared."]
    if pictures is not None:
        sizes = [size for size in dict.fromkeys(pictures) if isinstance(size, str) and _PICTURE.match(size)]
        unsized = sum(1 for size in pictures if size not in sizes)
        if len(pictures) < 2:
            said.append("The film was rendered at %s and at no other size, length or argument of the render: the "
                        "delivered code was not held at another, and may not support it."
                        % (sizes[0] if sizes else "the declared commands' own size"))
        else:
            at = ", ".join(sizes[:-1]) + (" and " if sizes[1:] else "") + "".join(sizes[-1:])
            lacking = "; %d %s no picture size on record" % (unsized, "has" if unsized == 1 else "have") if unsized else ""
            said.append("The film was rendered by the %d declared commands alone%s: no other size, length or argument of "
                        "the render was held, and the delivered code may not support one."
                        % (len(pictures), " (at " + at + lacking + ")" if sizes else ""))
    if match == "visual":
        version = accepted.get("bounds") if isinstance(accepted, dict) else None
        said.append("The delivered code's film was held to look the same as the original's, not to equal frames: the "
                    "pictures its encoder reads lie within %s of the original's pictures, and the film is what the "
                    "original's own encoder makes of them."
                    % ("the bounds of version %d" % version if type(version) is int else "fixed bounds"))
        if wider:
            from .product_visual import FACTOR
            names = list(wider)
            said.append("Not every one of those bounds is the version's own: the original's own renders of %s differ "
                        "from each other, and a figure whose bound of the version is less than %g times that difference "
                        "was held to that instead (%s)."
                        % ("the command " + names[0] if len(names) == 1
                           else "the commands " + ", ".join(names[:-1]) + " and " + names[-1],
                           FACTOR, "; ".join("%s: %s" % (name, ", ".join(wider[name])) for name in names)))
    if match == "tolerance":
        from .product_tolerance import FACTOR
        said.append("The original's own renders differ from run to run: the delivered code was held to within %g times "
                    "that measured difference, not to equal frames." % FACTOR)
    if out.get("files"):
        said.append("%d files of the original are not in the delivery because no declared command read them: a use "
                    "of the project that needs them was not held." % out["files"])
    return said


def never_ran(coverage, listed):
    """How much of the original's code never ran when the job rendered it with its code counting
    (``coverage``: what collect_product_coverage kept, ``product/coverage.json`` of the job;
    ``listed``: the units)::

        {"commands": ["film"],             # the commands whose render was counted
         "counted": 5120, "never": 840,    # the lines whose code the counts speak of, and those of them that never ran
         "units": {"scene-a": {"files": 4, "spoken": 3, "counted": 900, "never": 200}}}   # by unit; spoken: its
                                                                                # files the counts say something of

    None where the job kept no such record or the record speaks of no line. The counts are of the
    ORIGINAL, taken before any author was called: a hint of what the film does not use, and no
    measure of what was taken out. A line is one that holds code a compiler or an interpreter
    counts; a unit none of whose files was counted has ``spoken`` 0."""
    from . import product_coverage
    kept = coverage.get("lines") if isinstance(coverage, dict) else None
    if not isinstance(kept, dict):
        return None
    shares = {name: product_coverage.share(entry) for name, entry in kept.items() if isinstance(name, str)}
    shares = {name: share for name, share in shares.items() if share["counted"]}
    if not shares:
        return None
    units = {}
    for unit in listed or ():
        if isinstance(unit, dict) and isinstance(unit.get("id"), str) and _UNIT.match(unit["id"]):
            files = [name for name in unit.get("files") or () if isinstance(name, str)]
            spoken = [shares[name] for name in files if name in shares]
            units[unit["id"]] = {"files": len(files), "spoken": len(spoken),
                                 "counted": sum(share["counted"] for share in spoken),
                                 "never": sum(share["never"] for share in spoken)}
    named = coverage.get("commands") if isinstance(coverage.get("commands"), list) else [coverage.get("command")]
    return {"commands": [name for name in named if isinstance(name, str) and _COMMAND.match(name)],
            "counted": sum(share["counted"] for share in shares.values()),
            "never": sum(share["never"] for share in shares.values()), "units": units}


def build(block, *, observations, contract=None, units_listed=None, original=None, measurement=None, history=(),
          level=None, coverage=None):
    """The ``product`` block of a product job's delivery result (see the module docstring; ``level``: units;
    ``coverage``: never_ran, whose answer is the block's ``coverage`` where there is one)."""
    hidden_ids = hidden(contract)
    match, found, _, _ = rows(block, observations, sealed_match(contract), hidden_ids)
    out = left_out(contract, original, measurement)
    listed = units(units_listed, original, measurement, history, level)
    accepted, table = acceptance(contract), commands(block, found, contract, hidden_ids)
    # A job whose manifest declares no space was held at the declared commands' own sizes and at no other.
    pictures = [row["picture"] for row in table if row["tier"] != HIDDEN] if hidden_values(contract) is None else None
    counted = never_ran(coverage, units_listed)
    return {"kind": KIND, "match": match, "acceptance": accepted, "commands": table,
            "hidden_values": hidden_values(contract),
            "tolerance": tolerance(match, found), "visual": visual(match, found, accepted, hidden_ids),
            "original_jitter": original_jitter(match, contract), "candidate_difference": candidate_difference(found),
            "units": listed, "size": sizes(contract, original, measurement, listed, level),
            "passages": passages(history),
            "not_held": not_held(match, out, accepted, pictures, widened(contract)),
            "left_out": out,
            **({"coverage": counted} if counted else {})}


def size(counted, measurement):
    """The delivered code's size as a product job's delivery states it, from the product's own count
    (``counted``: sizes): the tokens of the files the job reduces in the original (``baseline_tokens``)
    and of the same files in the delivered code with the files it added (``total_tokens``), the
    percent that is kept, and whether the count is complete. One ruler for both sides, and no target:
    a product job has none, and nothing is said to be met or unmet. {} without a measurement."""
    if not isinstance(measurement, dict) or not isinstance(measurement.get("code"), dict):
        return {}
    baseline, total = counted["need_tokens"], counted["delivered_tokens"]
    return {"metric": "tokens", "tokenizer": measurement.get("tokenizer"), "baseline_tokens": baseline,
            "total_tokens": total,
            "retained_percent": 100 * total / baseline if baseline and total is not None else None,
            "complete": baseline is not None and total is not None and all(
                isinstance(measurement.get(side), dict) and measurement[side].get("complete") is True
                for side in ("original", "code"))}


def _named(names, most=5):
    return ", ".join(names[:most]) + (" and %d more" % (len(names) - most) if len(names) > most else "")


def gap_words(name, detail):
    """A gap of a product job's delivery in the words of its summary."""
    if name == "product_not_identical":
        observed = detail.get("commands") or {}
        return "product not identical: " + "; ".join(
            "%s (%s)" % (_named(ids), status.replace("_", " ")) for status, ids in sorted(observed.items()))
    if name == "product_not_compared":
        return ("product not compared: %d of %d declared commands have no comparison on the delivered code"
                % (detail.get("declared", 0) - detail.get("compared", 0), detail.get("declared", 0)))
    if name == "unstable_observations":
        return ("renders not stable: %s rendered the product and something else on the same code"
                % _named(detail.get("commands") or []))
    if name == "unresolved_unknowns":
        return "unresolved unknowns: %d recorded as blocked and not settled" % detail.get("count", 0)
    return name.replace("_", " ")


# Of which measures a result's first line gives the pair, in this order: the name of the figure, what it is a
# measure of, and what the figures are of.
_FIRST = (("mean", "picture", "the mean difference of a {0} by {0} block of a frame, in levels of 256"),
          ("rms", "sound", "the difference of a stretch of sound, as a share of full scale"))


def pairs(passed):
    """The measures whose two figures a first line gives of a pass within tolerance (``passed``: tolerance), as
    rows of _FIRST: of the picture's mean and the sound's root mean square, those that both sides have a figure
    of and that differ on a side. A measure whose two figures are zero says nothing of where the renders
    differ: a film whose frames are the same every time and whose sound is not is said by its sound. Where no
    measure differs, the first that both sides have; none where no measure has both figures."""
    both = [item for item in _FIRST if item[0] in passed["original"] and item[0] in passed["candidate"]]
    return [item for item in both if passed["original"][item[0]] > 0 or passed["candidate"][item[0]] > 0] or both[:1]


def _figure(value):
    """A measured figure in three significant digits and without an exponent, as the report and the run page
    write one."""
    return format(Decimal("%.3g" % value), "f")


def _unseen(product):
    """The hidden values a job whose manifest declares a parameter space was held to, in words (none drawn is
    said too); None for a job without a space, of which nothing changes."""
    count = product.get("hidden_values")
    if count is None:
        return None
    return "no hidden value" if not count else "%d hidden %s no author saw" % (count, "value" if count == 1 else "values")


def mode_words(product):
    """The mode a product was held in, as the first words of every summary of its delivery: "Exact
    mode", "Tolerance mode" or "Visual mode", the last with the version of its bounds; and, where a
    visual acceptance was asked and the job holds the film frame for frame, that and why
    (``acceptance`` of the block: product_contract.acceptance_words). A block without a readable
    record of what was asked says the match's mode alone."""
    accepted = product.get("acceptance") if isinstance(product.get("acceptance"), dict) else {}
    if product["match"] == "visual":
        version = accepted.get("bounds")
        return "Visual mode" + (" (bounds of version %d)" % version if type(version) is int else "")
    from . import product_contract
    why = product_contract.acceptance_words(accepted) if accepted else None
    return ("Tolerance mode" if product["match"] == "tolerance" else "Exact mode") + (" (%s)" % why if why else "")


def _verified(product):
    """What a first line counts beside its verdict: how many commands the manifest declares, and of
    a manifest with one command its id and the size of its picture, the one size the film was
    verified at; then how many hidden values the job was held to, where its manifest declares a space."""
    plain, unseen = [row for row in product["commands"] if row["tier"] != HIDDEN], _unseen(product)
    count = "%d %s" % (len(plain), "command" if len(plain) == 1 else "commands")
    if len(plain) == 1:
        count += ", " + plain[0]["id"] + (" at " + plain[0]["picture"] if plain[0].get("picture") else "")
    return count + (" and " + unseen if unseen else "")


def _visual_words(product, count):
    """The first words of a delivery held in visual mode: that every render is identical (no bound
    was used), or how many commands passed within the bounds and the figure that used the largest
    share of its bound, with its reading and its bound; where the manifest declares several
    commands, the command that share was read in (a quick command is called one: its film is not
    the delivered one); where that bound is the wider one of an output whose original's own
    renders differ, that it is; that the figures are not on record where the comparisons hold
    none."""
    mode, passed = mode_words(product), product.get("visual")
    if not passed:
        return ("%s: every render of the delivered code is identical to the original's, frame by frame (%s); no bound "
                "was used" % (mode, count))
    worst = (passed.get("figures") or {}).get(passed.get("worst"))
    figure = ("the largest share of a bound that was used is %s%% (%s: %s, at most %s allowed)"
              % (_figure(100 * worst["share"]), dict(VISUAL)[passed["worst"]], _figure(worst["reading"]), _figure(worst["bound"]))
              if worst else "the figures of that difference are not on record")
    plain = {row["id"]: row["tier"] for row in product["commands"] if row["tier"] != HIDDEN}
    if worst and len(plain) > 1 and worst.get("command") in plain:
        figure += ", read in the %scommand %s" % ("quick " if plain[worst["command"]] == "probe" else "", worst["command"])
    if worst and worst.get("widened"):
        from .product_visual import FACTOR
        figure += ("; that bound is wider than the version's own, %g times what the original's own renders differ by"
                   % FACTOR)
    return ("%s: every render of the delivered code is identical to the original's or looks the same, the pictures its "
            "encoder reads within the bounds (%s, %d within the bounds): %s" % (mode, count, passed["commands"], figure))


def held_words(product):
    """What every render of a delivery whose declared commands all hold showed, as the first words of its
    result: the mode (mode_words: also why it is not the one that was asked); in exact mode, and in
    tolerance mode where every command is identical, that the renders are identical (a tolerance that
    was not used is said so); where a command passed within tolerance, how far a render may lie from
    the original and BOTH figures of each measure that differs (pairs: the original's own largest
    difference and the delivered code's, of the picture, of the sound, or of both, each named), or
    that they are not on record; in visual mode the version of the bounds and the largest share of a
    bound that was used (_visual_words). Beside the number of the manifest's commands stands the
    one command's id and picture size where the manifest declares one, and how many hidden values
    the job was held to where it declares a space (_verified)."""
    count, mode = _verified(product), mode_words(product)
    identical = "every render of the delivered code is identical to the original's, frame by frame"
    if product["match"] == "visual":
        return _visual_words(product, count)
    if product["match"] != "tolerance":
        return "%s: %s (%s)" % (mode, identical, count)
    passed = product.get("tolerance")
    if not passed:
        return "%s: %s (%s); no tolerance was used" % (mode, identical, count)
    from .product_tolerance import BLOCK
    figures = "; ".join(
        "in the %s the original's own renders differ by at most %s, the delivered code's from the original by at most %s (%s)"
        % (where, _figure(passed["original"][key]), _figure(passed["candidate"][key]), words.format(BLOCK))
        for key, where, words in pairs(passed)) or "the two figures of that difference are not on record"
    return ("%s: every render of the delivered code is identical to the original's or within %g times "
            "the original's own differences (%s, %d within tolerance): %s"
            % (mode, passed["factor"], count, passed["commands"], figures))


def summary(status, report, product):
    """The public sentences of a product job's delivery. The first says the mode the product was
    held in, how many hidden values a job with a space was held to, and how the delivery ended
    (held_words where every declared command holds); the gaps or failures follow by name."""
    mode, unseen = mode_words(product), _unseen(product)
    mode += ", held to " + unseen if unseen else ""
    if status == "succeeded":
        return held_words(product) + ". Code size is reported separately."
    words = "; ".join(gap_words(name, report["details"][name]) for name in report["gaps"]
                      if status != "delivered_with_failures" or report["details"][name]["failed"])
    if status == "completed_with_gaps":
        # What the renders showed is said where every gap is of something else (the size, the selection, a question).
        if not set(report["gaps"]) & {"product_not_identical", "product_not_compared", "unstable_observations"}:
            return held_words(product) + "; delivered with gaps (" + words + ")."
        return "%s: delivered with gaps (%s); no claim of an equal product is made." % (mode, words)
    return "%s: delivered for review with failures: %s." % (mode, words)
