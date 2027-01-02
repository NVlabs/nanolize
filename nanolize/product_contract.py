# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The product block of a manifest: what a product job holds its candidates to.

A repository whose purpose is to render a video is not held to checks of its parts. Its manifest
declares the commands that render and the files each of them writes (``product``, FIELD); the
verifier renders them on the original, fingerprints what they wrote and seals that, and a
candidate has to render the same. The block is the manifest's, so it is part of the manifest's
digest. A job whose reviewed manifest has it is a product job: its configuration holds the
normalized block under the same key (``enabled``), and no other job's configuration has the key.

    "product": {
      "kind": "video",                                 # the only kind (KINDS)
      "accept": "exact",                               # optional: what a film is held to (ACCEPTS), ACCEPT unless named
      "build": [{"argv": [...], "timeout": 900,        # 0 to MAX_BUILD_STEPS steps, run once in the tree of each
                 "env": {...}, "network": true}],      # side before its first command (BUILD_TIMEOUT unless named)
      "env": {"NAME": "value"},                        # of every build step and every command
      "commands": [                                    # 1 to MAX_COMMANDS
        {"id": "film-small", "tier": "probe",          # tier: one of TIERS, "full" unless named
         "argv": ["./render.sh", "384"],               # run with the tree's top as its directory
         "outputs": ["out/film-384.mp4"],              # 1 to MAX_OUTPUTS files below the tree, made by this run
         "cpus": 8, "gpus": 0, "timeout": 900,         # timeout: up to MAX_TIMEOUT seconds, TIMEOUT unless named
         "env": {...}, "limits": {"processes": N, "memory_mb": M}}],
      "segment": {"command": "film-small",             # optional: the form of a command that renders a range of
                  "argv": ["./render.sh", "384", "{first}", "{count}"],   # its frames, FIRST and COUNT in argv
                  "outputs": ["out/part.mp4"], "timeout": 900},
      "space": {"argv": ["./render.sh", "{value}"],    # optional: a parameter the project supports over a range
                "outputs": ["out/film-{value}.mp4"],   # or a list; VALUE in argv, and in outputs where they
                "range": {"from": 320, "to": 3840, "step": 4},            # follow it; "values": [...] in place
                "samples": 2, "cpus": 8, "timeout": 900}                  # of "range" for a list
    }

At least one command has the tier ``full`` (what is delivered: every one of them has to be the
same in the end) and at most one the tier ``probe`` (the quick whole render a job compares while it
works); without a probe the first ``full`` command stands in for it (``probe``). A command keeps
``cpus``, ``env`` and ``limits`` only where the manifest names them, as a command claim does
(performance_commands); ``gpus`` (0 unless named), ``tier`` and ``timeout`` are always there. A
command has no ``network``: a render runs without one, and only a build step may ask for it.

``accept`` is what the owner asks a candidate's film to be held to: ``visual``, to look the same
(the pictures its encoder reads within fixed bounds of the original's), or ``exact``, the same
frame for frame. The block keeps the key only where the manifest names it, so it is read through
``asked``. Whether a job can hold its film the way that was asked is decided at its freeze, and
how two renders are then compared (exact, within a tolerance the freeze measured on the original,
or visual) is no field of the block: the sealed contract of the job has both, the first as its
``acceptance`` (``seal_acceptance`` makes that record and ``acceptance`` reads it).

Every refusal is one sentence that names the field.
"""
from __future__ import annotations

import copy
import math
from pathlib import PurePosixPath
import re
import unicodedata

FIELD = "product"                # the manifest's field, and the key of a product job's configuration
STRATEGY = "product"             # the strategy of every product job (strategies.product)
KINDS = ("video",)
TIERS = ("probe", "full")
MAX_COMMANDS = 16
MAX_BUILD_STEPS = 8
MAX_OUTPUTS = 8                  # files one command may declare
MAX_ENV = 64                     # names one ``env`` may set
TIMEOUT = 600                    # seconds one command may take, unless it says
BUILD_TIMEOUT = 900              # seconds one build step may take, unless it says
MAX_TIMEOUT = 14400              # four hours: a full render, where a check has one
MAX_CPUS = 1024
MAX_GPUS = 64
MAX_ARGV = 4096                  # arguments one command line may hold
MAX_TEXT = 32 * 1024             # characters of one argument, of one value of an ``env``
MAX_PATH = 1024                  # characters of one output path
MAX_VALUES = 64                  # values a ``space`` may list
MAX_NUMBER = 2 ** 53             # the largest whole number a ``space`` may name, either way: what every reader of JSON keeps
SAMPLES = 2                      # values of a ``space`` the verifier draws, unless it says
FIRST, COUNT, VALUE = "{first}", "{count}", "{value}"
_LIMITS = {"processes": (16, 1000000), "memory_mb": (64, 16 * 1024 * 1024)}  # as a command claim's
_BLOCK = ("kind", "accept", "build", "env", "commands", "segment", "space")
_STEP = ("argv", "timeout", "env", "network")
_COMMAND = ("id", "tier", "argv", "outputs", "cpus", "gpus", "timeout", "env", "limits")
_SEGMENT = ("command", "argv", "outputs", "timeout")
_SPACE = ("argv", "outputs", "range", "values", "samples", "cpus", "gpus", "timeout")
# In a product job's directory: where its freeze keeps what it sealed (the block, what was asked and what is
# held, how renders are compared, each command's reference), and the ways two renders are compared.
DIRECTORY, CONTRACT = "product", "contract.json"
MATCHES = ("exact", "tolerance", "visual")
# What a candidate's film can be asked to be held to (the block's ``accept``), and what an absent key asks.
ACCEPTS = ("visual", "exact")
ACCEPT = "visual"
# Where the bounds of a visual acceptance are measured: on the pictures the encoder reads.
AT = ("pictures",)
# Why a job whose owner asked for a visual acceptance holds its film frame for frame, as the sealed record's
# ``why`` names it, each with the words a result and an event say it in.
WHYS = {
    "no_pictures": "the frames do not reach the encoder as picture files",
    "pictures_removed": "the render removed the files its film was encoded from before it ended",
    "pictures_outside": "the encoder read no picture inside the project, and read files the render wrote outside it",
    "film_joined": "the command that wrote the film read no picture, and made it from what earlier commands made of "
                   "the pictures",
    "film_changed": "the render changed the film after it was encoded from the pictures",
    "input_from_pictures": "the encoder also reads a file the render made from the pictures, as a second pass does",
    "no_encoder_command": "no recorded step of the render makes the film from the pictures",
    "encoder_not_repeatable": "the encoder does not make the same film of the same pictures twice",
    "no_trace": "the renders were not traced, or did what a trace does not follow, so what the encoder reads is not "
                "known",
    "pictures_unreadable": "the pictures the encoder reads cannot be packed and measured, or are not the same number, "
                           "size and format in every render of the original",
    "sound_not_repeatable": "the original's own renders differ in more than the frames of the picture",
    "hidden_values": "the product declares a space, and its hidden values are not compared by pictures",
    "not_measured": "whether the film can be held by its pictures could not be found out where the original was rendered",
}
# The name under which a kept render holds the packed pictures its encoder read, beside the render's outputs: no
# output's path begins with it, in any letter case (_path: a file system may hold "@Pictures" as the same name).
PICTURES = "@pictures"
_ACCEPTANCE = ("asked", "mode", "bounds", "at", "why")
_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,39}\Z")
_ENV_NAME = re.compile(r"[A-Za-z_]\w*\Z")
_WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")  # a value of a ``space`` that is no number: it is written into a path
_OWN = "NANOLIZE_"               # names of the verifier's own settings, which no command is given


def _refuse(where, problem):
    raise ValueError("Manifest " + FIELD + (" " + where if where else "") + ": " + problem)


def _fields(value, allowed, where, what):
    if not isinstance(value, dict):
        _refuse(where, what + " is an object {" + ", ".join(allowed) + "}")
    unknown = sorted(str(key) for key in value if key not in allowed)
    if unknown:
        _refuse(where, "unknown " + ("field " if len(unknown) == 1 else "fields ") + ", ".join(unknown) + " (" + what
                + " is {" + ", ".join(allowed) + "})")


def _argv(value, where):
    if not isinstance(value, list) or not value or not all(isinstance(item, str) and "\x00" not in item for item in value) \
            or not value[0]:
        _refuse(where, "argv must be a nonempty list of strings that starts with the program to run")
    if len(value) > MAX_ARGV or any(len(item) > MAX_TEXT for item in value):
        _refuse(where, "argv holds at most %d arguments of at most %d characters each" % (MAX_ARGV, MAX_TEXT))
    return list(value)


def _timeout(value, default, where):
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) \
            or not 1 <= value <= MAX_TIMEOUT:
        _refuse(where, "timeout must be a number of seconds from 1 to %d" % MAX_TIMEOUT)
    return value


def _env(value, where):
    if value is None:
        return {}
    if not isinstance(value, dict) or len(value) > MAX_ENV or not all(
            isinstance(key, str) and _ENV_NAME.match(key) and isinstance(item, str) and "\x00" not in item
            and len(item) <= MAX_TEXT for key, item in value.items()):
        _refuse(where, "env must map at most %d environment variable names to string values of at most %d characters"
                % (MAX_ENV, MAX_TEXT))
    own = sorted(key for key in value if key.startswith(_OWN))
    if own:
        _refuse(where, "env names " + own[0] + ", a setting of the verifier's own (every name that starts with " + _OWN
                + "), which no command is given")
    return {key: value[key] for key in sorted(value)}


def _whole(value, low, high, where, name, means):
    if type(value) is not int or not low <= value <= high:
        _refuse(where, "%s must be an integer from %d to %d: %s" % (name, low, high, means))
    return value


def _path(name):
    """Whether ``name`` is a path a command may write its output at: relative, spelled as every
    record spells it (one spelling of its letters too: composed), below the tree's top and outside
    Git's store under any spelling of its name, of a length a file system takes, and of characters
    that are what they look like in a record: none that controls a terminal, changes the direction
    of the text or ends a line. Nor does it begin with PICTURES, in any letter case: a kept render
    holds the pictures its encoder read under that name, beside its outputs."""
    return (isinstance(name, str) and bool(name) and len(name) <= MAX_PATH and "\\" not in name
            and not name.startswith("/") and PurePosixPath(name).as_posix() == name and name != "."
            and unicodedata.normalize("NFC", name) == name
            and not {"..", ".git"} & {part.lower() for part in PurePosixPath(name).parts}
            and PurePosixPath(name).parts[0].casefold() != PICTURES
            and not any(unicodedata.category(char) in ("Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp") for char in name))


def is_output_path(name):
    """Whether ``name`` is a path a command may write its output at (the block's rule for an
    output): for a reader that writes a value into a path the block gave it (product_space)."""
    return _path(name)


def _outputs(value, where, taken):
    """A command's ``outputs``, checked. ``taken``: path -> who writes it, of the commands before
    this one (and then of this one): no file is written by two, and none lies below another."""
    if not isinstance(value, list) or not 1 <= len(value) <= MAX_OUTPUTS or not all(_path(name) for name in value) \
            or len(set(value)) != len(value):
        _refuse(where, "outputs must list 1 to %d distinct relative paths of files below the tree, which this run makes"
                " (at most %d characters, no control or direction character, none under %s/ in any letter case)"
                % (MAX_OUTPUTS, MAX_PATH, PICTURES))
    for name in value:
        other = next((other for other in taken if other == name or (other + "/").startswith(name + "/")
                      or (name + "/").startswith(other + "/")), None)
        if other is not None:
            _refuse(where, "outputs names " + name + ", which " + ("is" if other == name else "lies on the path of "
                    + other + ",") + " an output of " + taken[other] + ": every output is a file of its own")
        taken[name] = where
    return list(value)


def _limits(value, where):
    if not isinstance(value, dict) or not value or set(value) - set(_LIMITS) or not all(
            type(value[key]) is int and _LIMITS[key][0] <= value[key] <= _LIMITS[key][1] for key in value):
        _refuse(where, "limits is an object {processes, memory_mb}: how many more processes of the account a build step "
                "or a run may start (%d to %d) and how many megabytes its processes may hold together (%d to %d)"
                % (*_LIMITS["processes"], *_LIMITS["memory_mb"]))
    return {key: value[key] for key in _LIMITS if key in value}


def _resources(value, where, kept):
    """The ``cpus`` and ``gpus`` of a command (or of a space's renders) into ``kept``."""
    if value.get("cpus") is not None:
        kept["cpus"] = _whole(value["cpus"], 1, MAX_CPUS, where, "cpus", "the processors of one node the render runs with")
    kept["gpus"] = _whole(value.get("gpus", 0), 0, MAX_GPUS, where, "gpus", "the GPUs of one node the render runs with")


def _step(value, where):
    _fields(value, _STEP, where, "a build step")
    kept = {"argv": _argv(value.get("argv"), where), "timeout": _timeout(value.get("timeout"), BUILD_TIMEOUT, where)}
    env = _env(value.get("env"), where)
    if env:
        kept["env"] = env
    if value.get("network") is not None:
        if type(value["network"]) is not bool:
            _refuse(where, "network must be true or false: whether the step keeps the machine's network")
        if value["network"]:
            kept["network"] = True
    return kept


def _command(value, where, ids, taken):
    _fields(value, _COMMAND, where, "a command")
    name = value.get("id")
    if not isinstance(name, str) or not _ID.match(name):
        _refuse(where, "id must be 1 to 40 of the characters a-z, 0-9 and -, and start with a letter or a digit")
    if name in ids:
        _refuse(where, "id " + name + " is the id of two commands")
    ids.add(name)
    where = "command " + name
    tier = "full" if value.get("tier") is None else value["tier"]
    if not isinstance(tier, str) or tier not in TIERS:
        _refuse(where, "tier must be " + " or ".join(TIERS) + ": probe for the quick whole render a job compares "
                "while it works, full for a render that is delivered")
    kept = {"id": name, "tier": tier, "argv": _argv(value.get("argv"), where),
            "outputs": _outputs(value.get("outputs"), where, taken)}
    _resources(value, where, kept)
    kept["timeout"] = _timeout(value.get("timeout"), TIMEOUT, where)
    env = _env(value.get("env"), where)
    if env:
        kept["env"] = env
    if value.get("limits") is not None:
        kept["limits"] = _limits(value["limits"], where)
    return kept


def _placed(argv, outputs, words, where, means):
    """Refuse a ranged or parametrized form that does not say where its numbers go."""
    missing = [word for word in words if not any(word in item for item in argv)]
    if missing:
        _refuse(where, "argv must name " + " and ".join(words) + ": " + means)
    return argv, outputs


def _segment(value, ids, taken):
    where = "segment"
    _fields(value, _SEGMENT, where, "the ranged form of a command")
    kept = {}
    if value.get("command") is not None:
        if not isinstance(value["command"], str) or value["command"] not in ids:
            _refuse(where, "command must be the id of the command whose render it gives a range of")
        kept["command"] = value["command"]
    kept["argv"], kept["outputs"] = _placed(
        _argv(value.get("argv"), where), _outputs(value.get("outputs"), where, taken), (FIRST, COUNT), where,
        "the first frame of the range and how many frames it has, which the verifier writes there")
    kept["timeout"] = _timeout(value.get("timeout"), TIMEOUT, where)
    return kept


def _space(value, taken):
    where = "space"
    _fields(value, _SPACE, where, "a parameter space")
    kept = {}
    kept["argv"], kept["outputs"] = _placed(
        _argv(value.get("argv"), where), _outputs(value.get("outputs"), where, taken), (VALUE,), where,
        "the value of the parameter, which the verifier writes there")
    if ("range" in value) == ("values" in value):
        _refuse(where, "says which values the parameter takes by exactly one of range and values")
    if "range" in value:
        stated = value["range"]
        if not isinstance(stated, dict) or set(stated) - {"from", "to", "step"} or not {"from", "to"} <= set(stated) \
                or not all(type(stated[key]) is int and abs(stated[key]) <= MAX_NUMBER for key in stated) \
                or stated.get("step", 1) < 1 or not stated["from"] < stated["to"]:
            _refuse(where, "range is an object {from, to, step} of whole numbers (none beyond 2**53 either way), from "
                    "below to and step at least 1")
        kept["range"] = {"from": stated["from"], "to": stated["to"], "step": stated.get("step", 1)}
        count = (stated["to"] - stated["from"]) // kept["range"]["step"] + 1
    else:
        stated = value["values"]
        # A value is written into an argument and into a path: a whole number, or a word of letters, digits, ".",
        # "_" and "-" that starts with a letter or a digit; no two of them are written the same.
        if not isinstance(stated, list) or not 2 <= len(stated) <= MAX_VALUES \
                or not all(type(item) is int and abs(item) <= MAX_NUMBER or isinstance(item, str) and _WORD.match(item)
                           for item in stated) \
                or len(set(map(str, stated))) != len(stated):
            _refuse(where, "values must list 2 to %d distinct whole numbers (none beyond 2**53 either way) or words "
                    "(letters, digits, ., _ and -)" % MAX_VALUES)
        kept["values"], count = list(stated), len(stated)
    kept["samples"] = _whole(value.get("samples", min(SAMPLES, count)), 1, min(4, count), where, "samples",
                             "how many of the values the verifier draws")
    if kept["samples"] > 1 and not all(VALUE in name for name in kept["outputs"]):
        # Two values that write one file cannot both be rendered and kept: said here, not when the job freezes.
        _refuse(where, "outputs must name " + VALUE + " in every path where more than one value is drawn (samples): each "
                "value's files are its own")
    _resources(value, where, kept)
    kept["timeout"] = _timeout(value.get("timeout"), TIMEOUT, where)
    return kept


def normalize(block):
    """The manifest's ``product`` block, checked, as a normalized manifest and a job keep it (see
    the module). Raises ValueError with one sentence that names the field."""
    _fields(block, _BLOCK, "", "the block")
    if block.get("kind") not in KINDS:
        _refuse("", "kind must be " + " or ".join(KINDS) + ": what the commands make")
    build = block.get("build", [])
    if not isinstance(build, list) or len(build) > MAX_BUILD_STEPS:
        _refuse("", "build must be a list of at most %d steps {" % MAX_BUILD_STEPS + ", ".join(_STEP)
                + "}, which are run once in the tree of each side before its first command")
    kept = {"kind": block["kind"]}
    if block.get("accept") is not None:
        if not isinstance(block["accept"], str) or block["accept"] not in ACCEPTS:
            _refuse("", "accept must be " + " or ".join(ACCEPTS) + ": what a candidate's film is held to, to look the "
                    "same as the original's or to be the same frame for frame (" + ACCEPT + " unless named)")
        kept["accept"] = block["accept"]
    kept["build"] = [_step(step, "build step #%d" % index) for index, step in enumerate(build, 1)]
    env = _env(block.get("env"), "")
    if env:
        kept["env"] = env
    stated = block.get("commands")
    if not isinstance(stated, list) or not 1 <= len(stated) <= MAX_COMMANDS:
        _refuse("", "commands must be a list of 1 to %d commands {" % MAX_COMMANDS + ", ".join(_COMMAND) + "}")
    ids, taken = set(), {}
    kept["commands"] = [_command(item, "command #%d" % index, ids, taken) for index, item in enumerate(stated, 1)]
    tiers = [item["tier"] for item in kept["commands"]]
    if "full" not in tiers:
        _refuse("", "commands must hold at least one command of the tier full: a render that is delivered")
    if tiers.count("probe") > 1:
        _refuse("", "commands must hold at most one command of the tier probe: the one quick whole render a job compares "
                "while it works")
    # What the ranged form and the parameter's renders write is no command's output, and neither's is the other's.
    if block.get("segment") is not None:
        kept["segment"] = _segment(block["segment"], ids, taken)
    if block.get("space") is not None:
        kept["space"] = _space(block["space"], taken)
        # The draw is unknown only among clearly more values than are drawn. Counted on the whole block: a
        # value a declared command renders, under any spelling of its command line, is none of them.
        from . import product_space  # it reads this module; asked for here, where a block is whole
        wanted = product_space.needed(kept["space"])
        left = product_space.left(kept, wanted)
        if left < wanted:
            _refuse("space", "leaves %d %s that no declared command renders, and at least %d are needed (%d, or %d for "
                    "each of its samples where that is more): the job draws its hidden values among them, and of fewer a "
                    "reader of the block could say which were drawn. Declare a space only where the project documents "
                    "that many values"
                    % (left, "value" if left == 1 else "values", wanted, product_space.MIN_LEFT, product_space.PER_SAMPLE))
    return kept


# What a manifest holds beside its product: its capabilities (the units the product is made of), the files it
# carries (those of the renders' need set that are no text) and nothing else.
_BESIDE = ("schema_version", "name", "goal", "capabilities", "checks", "carry", FIELD)


def require_manifest(manifest):
    """Refuse what a manifest that declares a product may not hold beside it (``manifest``: as it
    was written). A product manifest is generated from the renders, and its commands are its whole
    contract: it has no check, no field that belongs to checks, to tests that are designed or to a
    measured speed, and no capability of it declares an interface."""
    other = sorted(str(key) for key in manifest if key not in _BESIDE)
    if other:
        raise ValueError("Manifest " + other[0] + " does not go with " + FIELD + ": a product manifest holds "
                         + ", ".join(_BESIDE[:-1]) + " and " + FIELD + ", and its commands are its whole contract")
    if manifest.get("checks"):
        raise ValueError("Manifest checks must be empty beside " + FIELD + ": the product commands are the behavior "
                         "contract of a product job, which runs no check")
    for node in manifest.get("capabilities") if isinstance(manifest.get("capabilities"), list) else ():
        named = sorted({"surface", "interface", "interface_proposed"} & set(node)) if isinstance(node, dict) else []
        if named:
            raise ValueError("Manifest capability " + str(node.get("id")) + " declares " + named[0] + ", which does "
                             "not go with " + FIELD + ": a unit of a product has no interface of its own to hold, the "
                             "product is the contract")


def declared(config_or_manifest):
    """The product block of a job's configuration or of a manifest; None where it has none."""
    found = config_or_manifest.get(FIELD) if isinstance(config_or_manifest, dict) else None
    return found if isinstance(found, dict) else None


def enabled(config_or_manifest):
    """Whether the job of this configuration is a product job (it holds the normalized block),
    or the manifest declares a product. A tool only product jobs have is ``available`` by it."""
    return declared(config_or_manifest) is not None


def commands(block, tier=None):
    """The commands of a normalized ``block`` in the manifest's order; those of ``tier`` when one is named."""
    if tier is not None and tier not in TIERS:
        raise ValueError("tier must be " + " or ".join(TIERS))
    return [copy.deepcopy(item) for item in block["commands"] if tier is None or item["tier"] == tier]


def probe(block):
    """The command a job renders to compare while it works: the block's ``probe`` command, and
    without one its first ``full`` command, which is then compared at each of those steps."""
    found = commands(block, "probe") or commands(block, "full")
    return found[0]


def asked(block):
    """What the owner of ``block`` asks a candidate's film to be held to (one of ACCEPTS): the
    block's ``accept``, and ACCEPT for a block that names none. The one reader of that key."""
    found = block.get("accept") if isinstance(block, dict) else None
    return found if isinstance(found, str) and found in ACCEPTS else ACCEPT


def seal_acceptance(asked, mode="exact", why=None, bounds=None, at=None):
    """The record of what a job holds its film to, as its freeze seals it under ``acceptance`` of
    the contract: ``{"asked", "mode", "bounds", "at", "why"}``.

    ``asked`` is the block's (``asked``) and ``mode`` what the job does, each one of ACCEPTS. A job
    never holds less than was asked: ``exact`` that was asked is ``exact``. In the mode ``visual``
    the record names the version of the bounds a picture is held within (``bounds``: a whole number
    from 1) and where they are measured (``at``: one of AT), and no ``why``. In the mode ``exact``
    it names neither, and ``why`` says why a visual acceptance that was asked is not used (one of
    WHYS; None where exact was asked). Raises ValueError for anything else: a record that says two
    things is never sealed."""
    if asked not in ACCEPTS or mode not in ACCEPTS:
        raise ValueError("acceptance: asked and mode are each " + " or ".join(ACCEPTS))
    if mode == "visual":
        if asked != "visual":
            raise ValueError("acceptance: a job that was asked for exact holds its film exactly")
        if type(bounds) is not int or bounds < 1 or at not in AT or why is not None:
            raise ValueError("acceptance: the mode visual names the version of its bounds (a whole number from 1) and "
                             "where they are measured (" + " or ".join(AT) + "), and no why")
    elif bounds is not None or at is not None:
        raise ValueError("acceptance: the mode exact has no bounds and no place they are measured at")
    elif (why is None) != (asked == "exact") or why is not None and (not isinstance(why, str) or why not in WHYS):
        raise ValueError("acceptance: why is one of " + ", ".join(WHYS) + " where visual was asked and the mode is "
                         "exact, and nothing where exact was asked")
    return {"asked": asked, "mode": mode, "bounds": bounds, "at": at, "why": why}


def acceptance(contract):
    """What the job of a sealed product contract holds its film to: its ``acceptance`` record
    (``seal_acceptance``), checked. A contract that has no such record was sealed before a job
    could be asked for anything but equal frames: it answers ``exact`` that was asked and is held.
    Raises ValueError for what is no contract, for a record of another shape, and for one that
    does not go with the contract's ``match``, with or without the record: in the mode ``visual``
    the match is ``visual`` and nothing else; in the mode ``exact`` it is ``exact`` or
    ``tolerance``, or none (no key, or None) where the freeze gave no reference. A match this
    code does not know goes with no mode. Nothing reads a mode from a record that says two
    things."""
    if not isinstance(contract, dict):
        raise ValueError("acceptance: a sealed product contract is an object")
    if "acceptance" not in contract:
        record = seal_acceptance("exact")
    else:
        found = contract["acceptance"]
        if not isinstance(found, dict) or set(found) != set(_ACCEPTANCE):
            raise ValueError("acceptance: the record is an object {" + ", ".join(_ACCEPTANCE) + "}")
        record = seal_acceptance(found["asked"], found["mode"], found["why"], found["bounds"], found["at"])
    match = contract.get("match")
    known = isinstance(match, str) and match in MATCHES
    if known:
        goes = (match == "visual") == (record["mode"] == "visual")
    else:
        goes = match is None and record["mode"] == "exact"
    if not goes:
        raise ValueError("acceptance: the mode " + record["mode"] + " does not go with "
                         + ("the match " + match if known else "a contract without a match" if match is None
                            else "a match that is none of " + ", ".join(MATCHES)))
    return record


def mode(contract):
    """The mode a sealed product contract's job holds its film in (``acceptance``): one of ACCEPTS."""
    return acceptance(contract)["mode"]


def acceptance_words(record):
    """Why the mode of an acceptance record is not the one that was asked, as the words a result's
    first line and an event say it in; None where it is the one asked."""
    if record["mode"] == record["asked"]:
        return None
    return "visual acceptance was asked and is not used: " + WHYS[record["why"]]


def referenced(sealed, block):
    """The ids of the ``full`` commands of ``block`` (the job's normalized block) that a sealed
    product contract holds a reference for (``sealed``: what a product job's freeze wrote as
    DIRECTORY/CONTRACT: how renders are compared, ``match``, and ``commands``, a mapping by
    command id, each with its ``reference``, whose ``outputs`` hold the ``digest`` of each file the
    command writes), in the block's order: the commands a candidate can be held to. None of them
    for a record that is no sealed contract (it names no way two renders are compared, MATCHES),
    and none whose reference lacks the digest of one of its declared outputs."""
    if not isinstance(sealed, dict) or sealed.get("match") not in MATCHES:
        return []
    kept = sealed.get("commands")
    kept = kept if isinstance(kept, dict) else {}

    def held(command):
        """Whether the record holds a digest for every output the command declares."""
        reference = kept[command["id"]].get("reference") if isinstance(kept.get(command["id"]), dict) else None
        outputs = reference.get("outputs") if isinstance(reference, dict) else None
        return isinstance(outputs, dict) and all(
            isinstance(outputs.get(name), dict) and isinstance(outputs[name].get("digest"), str) and outputs[name]["digest"]
            for name in command["outputs"])
    return [item["id"] for item in commands(block, "full") if held(item)]


def summary(block):
    """What a review's receipt says of a product manifest: what it asks a candidate's film to be
    held to (``accept``: one of ACCEPTS, as ``asked`` reads it, so ACCEPT for a block that names
    none) and each command's id, tier and outputs."""
    return {"kind": block["kind"], "accept": asked(block),
            "commands": [{"id": item["id"], "tier": item["tier"], "outputs": list(item["outputs"])}
                         for item in block["commands"]]}


def environment(block, entry=None):
    """What a build step or a command of ``block`` is given beside the environment it runs in: the
    block's ``env`` and over it ``entry``'s own (a normalized build step or command)."""
    return {**block.get("env", {}), **((entry or {}).get("env") or {})}


def strategy(policy=None, job_timeout=None):
    """The strategy setting a product job's configuration keeps: its name, and the parallel mode
    where the owner switched it on (``policy``: the review's ``controller_policy``, of which a
    product job takes nothing else; ``refusal`` says so before this is asked)."""
    mode = None
    if isinstance(policy, dict) and policy.get("parallel") is not None:
        # The mode's own rules, as a controller job's policy has them. The runner named here is no part of what
        # is asked: the rule about a controller's own runner is not a product job's, which has no such agent.
        from .strategies.controller import normalize_policy
        mode = normalize_policy({"parallel": policy["parallel"]}, ("codex",), job_timeout).get("parallel")
    return {"name": STRATEGY, **({"parallel": mode} if mode else {})}


# The job tools of a job of checks that have nothing to do in a product job: it captures no baseline of checks,
# designs no test, settles no untested capability, runs and compares no check, installs nothing and measures no
# speed. Its strategy never calls them; called by hand they answer "blocked" and change nothing.
NOT_OF_PRODUCT = frozenset({"capture_baseline", "design_leaf_tests", "settle_untested", "run_checks", "compare_behavior",
                            "check_installation", "compare_performance"})


def tool_refusal(config, name):
    """Why the job tool ``name`` does not run in the job of ``config``, as the reason of a blocked
    call; None for every tool of a job that is no product job, and for the tools a product job has."""
    if name in NOT_OF_PRODUCT and enabled(config):
        return ("This is a product job, which has no checks: " + name + " has nothing to do in it. What its commands "
                "render on the original is captured by capture_product_reference, and a candidate is held to it by "
                "compare_product")
    return None


def _goes(option, why):
    return option + " does not go with a product manifest: " + why


def refusal(options):
    """The options of a review that cannot go with a product manifest, a sentence for each that names
    it; None where every one can. ``options``: what the review is made with, by the names the
    review and its controller take them (execution.ExecutionController). An option nobody named
    (None, or the value that says "the default") is refused for nothing."""
    return ". ".join(_refused(options.get)) or None


def _refused(given):
    """The sentences of ``refusal``, in the order the options are asked after."""
    if given("strategy") not in (None, "controller", STRATEGY):
        yield _goes("strategy " + str(given("strategy")), "its job has the strategy " + STRATEGY + ", the fixed order "
                    "of a product job (freeze the renders, reduce the original in place, compare)")
    policy = given("controller_policy")
    if policy and (not isinstance(policy, dict) or set(policy) - {"parallel"}):
        named = sorted(str(key) for key in set(policy) - {"parallel"}) if isinstance(policy, dict) else []
        yield _goes("controller_policy" + (" " + ", ".join(named) if named else ""), "a product job has no controller "
                    "agent, and takes of that policy only parallel")
    from .performance import normalize as performance
    if performance(given("performance")) is not None:
        yield _goes("performance", "a product job measures no speed; its commands are held to what they render")
    if given("pair") == "on":
        yield _goes("pair on", "a product job reduces the original in its one workspace and imports no draft")
    if given("carry"):
        yield _goes("carry", "a product job's candidate holds the files its renders read, of which the manifest's own "
                    "carry names those that are no text, and nothing is kept at an owner's word")
    if given("check_validation") not in (None, False, {}):
        yield _goes("check_validation", "no test is designed for a product job and nothing is knocked out; its commands "
                    "are the contract")
    for name in ("prepare_checks", "candidate_checks", "installation_checks"):
        if given(name):
            yield _goes(name, "a product job has no checks of an owner's; its commands build and run every candidate "
                        "in a fresh export")
    if given("known_unstable_checks"):
        yield _goes("known_unstable_checks", "a product manifest has no checks")
    overlap = given("original_overlap")
    if overlap is not None and overlap is not False:
        from .original_overlap import normalize as overlap_setting
        if overlap_setting(overlap)["mode"] != "off":
            yield _goes("original_overlap", "a product job's candidate starts as the original and is reduced in place, "
                        "so its source is the original's by design")
