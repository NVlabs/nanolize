# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The rewrite steps of a product job: its first candidate, and what its saves hold drafts to.

A product job (its manifest has ``product``: the job's contract is what its render commands write)
does not start from an empty workspace. start_from_original lays the original's own files that the
product needs into the workspace and saves them as the job's first candidate; every author call
after it makes one unit of those files smaller in place. What a save of such a job refuses beside
what every job refuses is product_drafts': a change outside the call's unit, a file that is not
text, a text file that is mostly literal data, and a unit whose files hold more information than
the same unit's files in the original. They are asked wherever a change enters a candidate, by one
function (rules): the save of the job's drafts, the save of a workspace's drafts, a merge. One kind
of call is for files of several units, the call for a group of repeated passages (product_shared),
and rules holds its drafts to that layer's own: the group's files and one new file, and the group's
information.

The tools here are a product job's alone (``available``): no other job is shown or given them.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
import uuid

from .. import execution as ex
from .. import product_drafts, prompts
from ..product_contract import enabled  # whether a job is a product job: these tools are available to no other
from .. import rewrite_stages as stages
from . import Refused, ledger, tool

DIRECTORY = "product"  # the job's directory of what its product steps keep
START_EVENT = "product_start"  # the phase of the first candidate's event (run_dashboard.PHASE_STAGE: rewrite)
# What the freeze of a product job leaves in DIRECTORY, as far as an author's feedback reads it: the units
# (each with the steps of the recorded render that run its programs), the graph of that render's steps, the
# segments of the product and the sealed product contract (of which only how the job compares is read).
UNITS, GRAPH, SEGMENTS, CONTRACT = "units.json", "graph.json", "segments.json", "contract.json"
# And what collect_product_coverage left there, where the job rendered the original once more by its delivered
# commands with its compilers and its interpreter counting what ran (product_coverage.collect's answers, as one:
# product_coverage.union): {"command": the first command that gave counts, "commands": all that did, "unrun": the
# functions that ran in none of those renders, by file, "lines": the lines of each file that never ran and that
# ran, "languages", "nothing_for": the files of which nothing can be said, "left_out": {command: why it gave no
# counts}, where there is one}. A hint for authors and nothing else: no step reads it as evidence.
COVERAGE = "coverage.json"
COVERAGE_EVENT = "product_coverage"  # the code of the step's one event (with "_none" where it left no hints)
# The reasons a caller can give that step to render nothing (its ``skip``), each with what the event says of it.
SKIPS = {"no_time": "the time the job has left does not hold the renders that count it beside the comparisons the "
                    "job still owes"}
# By which commands that render is made, and how long the render by one of them may take (``measured``,
# ``counting_seconds``). A counting render is one more whole render at the delivered size, and a slower one:
# its compiled code counts every arc it takes, with nothing put into its callers early, and its interpreter is
# told what it runs.
MAX_MEASURED = 4  # the commands of one job that are measured, at most: a hint is worth a few renders, not a job
# Of what the reference's render of a command took, how much its counting render may take. The value is a
# choice and no measurement: it says what a hint may cost, a few renders of the film. A render that needs more
# (an interpreter that is told every line of a long loop) is ended, and its command is no part of the hint.
COVERAGE_FACTOR = 4
# The seconds one counting render has beside that: what a batch is given for making its export and for reading
# what the command wrote (product_runs: EXPORT_SECONDS and FINGERPRINT_SECONDS, 900 together), and 300 for
# reading the counts, which is one run of the compiler's own reader a count file.
COVERAGE_ALLOWANCE = 1200
MAX_REPLAY, MAX_SEGMENTS, MAX_DUPLICATES = 200, 500, 100  # what one feedback lists of each, at most
MAX_UNTOLD = 12  # the names of a recorded command's own variables one feedback gives, at most (recorded)
MAX_UNRUN = 200  # the functions one feedback names of one file as not run, at most
MAX_OUTPUTS, MAX_NAMED = 8, 20  # the outputs of one command a feedback lists the pictures' readings of; the paths one names
MAX_UNRUN_RANGES, MAX_UNRUN_RANGES_CALL = 80, 400  # the ranges of lines one feedback tells as not run: of one file, and in all
MAX_TEXT = 2 << 20  # bytes of a file in which lines are looked for
# What a later step may leave in DIRECTORY of the files it made of passages several units shared: {"groups":
# [{"file": the new file, "files": the files its passages came from}]}. Read where it is there, to find in such a
# file the lines that never ran in the files it was made of.
PASSAGES = "passages.json"
NOT_SHOWN = "(a path of the job's own: not shown)"  # in the place of a recorded command's word that names one
# What a repair is told of a declared command that failed on the candidate (failed, printed).
# How it ended, in the words of its row; "not_started" is its record's (the row calls that one "failed").
ENDED = ("failed", "timed_out", "over_limit", "output_missing", "not_started")
LINES, LINE = 12, 240  # of each stream it printed: the lines that are told at most, and the characters of one
MORE = "…"  # in a line that is told: where characters of it are left out
# The directory a comparison's render makes for one export of a candidate (product_runs._alone: the prefix and
# the eight characters tempfile gives a name), wherever the machine that rendered keeps it, as the command's
# own words can hold it. The export's tree is that directory's product_runs.TREE; the rest of it (the render's
# scratch, the pictures it keeps) is the job's own. A path is taken for one only where it begins as an
# absolute path does (_BEGINS) and goes down through directories whose names are made of the characters names
# are usually made of (_DOWN). So a file of the project keeps its name whatever it is called
# (docs/nanolize-product-settings), and what stands before the export's path in the same word stays: an
# archive before its member, the other side of a pipe, an arrow or a plus sign, the key of a value.
# (Not recognised, or not whole: an export below a directory whose name holds a space, a bracket or a plus
# sign, which the system's temporary directory can have; the guide says it as a limit.)
# A path begins at the edge of a word (_EDGE), and also behind a flag of one letter or an @ that stands at
# such an edge itself: a compiler's line as make shows it joins a path to its flag (-I/usr/include,
# -o/tmp/a.o), and a file of arguments is named behind an @. Not behind a longer flag (-isystem/usr/include)
# nor a letter of a word: -Ilib/app is a flag with a path of the project, and lib/app a path of it.
_NAME = r"nanolize-product-[a-z0-9_]{8}"
_EDGE = r"(?<![\w.@%~/-])"  # no character of a path before it
_BEGINS = r"(?:" + _EDGE + r"|(?<=" + _EDGE + r"-[A-Za-z])|(?<=" + _EDGE + r"@))"
_DOWN = r"/+(?:[\w.@%~-]+/+)*?"
_REST = r"[^\s'\"]*"  # what follows a place's name in the same word: the rest of a path
# What a person does not see in a line and a model reads: a colour or cursor sequence, whole; the marks of
# direction, the characters of no width and the tag characters; and every control character.
_SEQUENCE = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)?|[@-Z\\^_])")
_UNSEEN = re.compile("[\u00ad\u061c\u180e\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff\ufff9-\ufffb\U000e0000-\U000e007f]")
_CONTROL = re.compile("[\x00-\x1f\x7f-\x9f\u2028\u2029]")
OBSERVATION = "product"  # the kind of the ledger's artifact a comparison of the product saves (compare_product)
GOOD = ("identical", "within_tolerance", "within_bounds")  # the outcomes of a comparison whose candidate renders the product
REVERT_MODE = "product_revert"  # the mode of the candidate a revert saves
COPIES_MODE = "product_copies"  # the mode of the candidate that the merge of identical files saves
PATHS = {"type": ["array", "null"], "items": {"type": "string", "maxLength": 1000}, "minItems": 1, "maxItems": 5000}
# In the record of a candidate of a product job (how it was made): {path: unit} for those of its files that the
# original's commit does not hold, each with the unit of the author call that added it. Such a file is that unit's
# from then on: only its calls change it, and it counts where the unit's information is measured.
ADDED = "product_added"


def _sealed(state):
    return None if state.checkpoint else "A product job's candidates need the sealed contract (seal_contract first)"


def owned_files(plan):
    """The files the selected capabilities of ``plan`` own (a product plan's units), as a set."""
    kept = set(plan["selection"]["kept"])
    return {name for node in plan.get("capabilities") or () if node.get("id") in kept for name in node.get("files") or ()}


def owning_units(plan):
    """The units of a product plan as the order layers them: [{"id", "files", "depends_on"}] of the
    selected capabilities that own files, each with the units among them that it declares it needs
    (strategies.product.units cuts the layers from the same)."""
    kept = set(plan["selection"]["kept"])
    files = {node["id"]: sorted(node["files"]) for node in plan.get("capabilities") or ()
             if node.get("id") in kept and node.get("files")}
    needs = {node["id"]: node.get("depends_on") or () for node in plan["manifest"]["capabilities"]}
    return [{"id": name, "files": files[name], "depends_on": sorted(other for other in needs.get(name, ()) if other in files)}
            for name in files]


def kept_files(plan):
    """The files a product job keeps as the original's in every candidate (the manifest's carry: what
    the renders read that is not text), as a set."""
    from ..capabilities import carried_paths
    return set(carried_paths(plan))


def notices(names):
    """The license notices among the paths ``names``: a file that is neither source nor a test and
    whose name begins with LICENSE, COPYING or NOTICE, as the seal of every other job protects them
    (rewrite.protected_files). A product job's first candidate holds them beside what the product
    needs: no render reads a license, and no edition of a project is delivered without it."""
    from ..repository import classify
    return {name for name in names if classify(name) == "other"
            and Path(name).name.upper().startswith(("LICENSE", "COPYING", "NOTICE"))}


def unit_paths(plan):
    """{unit: the paths it owns} for the selected capabilities of ``plan`` that own files (a product
    plan's units)."""
    kept = set(plan["selection"]["kept"])
    return {node["id"]: set(node["files"]) for node in plan.get("capabilities") or ()
            if node.get("id") in kept and node.get("files")}


def candidate_files(root):
    """The drafts in ``root`` that a save would make the candidate's ({path: sha256}), as integration
    takes them: not what lies in a directory of build output at the top (which no candidate takes
    from the drafts), not a file other tools run or obey, not the report mapping, and no link."""
    import hashlib
    from .. import rewrite
    from ..iteration import ITERATION_MARKER, is_valid_marker_file
    root, found = Path(root), {}
    for path in stages._draft_entries(root)[0]:
        name = path.relative_to(root).as_posix()
        if (path.is_symlink() or not path.is_file()
                or name == rewrite.REPORT_MAPPING
                or (name == ITERATION_MARKER and is_valid_marker_file(path))
                or rewrite.acted_on(name)
                or rewrite._directory_kind(root, Path(name).parts[:-1]) not in ("normal", "unmeasured")):
            continue
        found[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return found


def first_candidate(state):
    """The id of the job's first candidate (the one its latest start_from_original made), or None."""
    for op in reversed(state.history):
        if op.get("tool") == "start_from_original" and op.get("status") == "ok" and (op.get("result") or {}).get("candidate_id"):
            return op["result"]["candidate_id"]
    return None


_BEFORE = {}  # (the job's directory, its first candidate) -> before(): the original's files are read once a process


def before(ctx, plan):
    """What the original holds, for the measure of information (product_drafts.grown): ``{"sizes":
    the information of each unit's files and of all files together, "kept": the kept paths they
    leave out}``, read from the archive of the job's first candidate (the files start_from_original
    laid, which are the original's own). None before the first candidate."""
    from .authoring import saved
    first = first_candidate(ctx.state)
    if first is None:
        return None
    key = (str(ctx.job_dir), first)
    if key not in _BEFORE:
        _, archive = saved(ctx, first)
        kept = sorted(kept_files(plan))
        # (With the kept paths the figures leave out: what is measured against them leaves out the same.)
        _BEFORE[key] = {"kept": kept, "sizes": product_drafts.unit_information(
            archive, candidate_files(archive), unit_paths(plan), kept=kept)}
    return _BEFORE[key]


def rules(ctx, plan, authoring, *, start=None, asked=None, measure=True):
    """What the rules of a product job read for the drafts in ``authoring`` (rewrite.integrate's
    ``product``, and judge): the original's commit, the files and modes of the candidate the drafts
    started from (``start``: its id; None: no candidate), the paths the author call whose drafts
    they are may change (``asked``: its request or the job's record of it, which names its unit by
    a scope or by capabilities; None, or one that names neither: no call's drafts, and nothing is
    another unit's), to which unit each file counts that the original does not hold (ADDED), and
    what the measure of information reads (``measure``: False for the first candidate, which is
    the original's files and what later candidates are measured against).

    A file the original does not hold counts for a unit by what the record of the start candidate
    says; a file that candidate does not hold is new, and the call's (the first unit it names);
    for drafts of no call (a merge, a restore, a revert) by what the newest record of any candidate
    of the job says of the path. A file no record names counts for no unit, and for the whole.

    A call for a group of repeated passages (``asked`` names it under ``passages``, and the job's
    layer of them is open: product_shared.group) is for files of several units: the paths it may
    change are the group's files and the one new file the job named, and no other path at all
    (``only``); the new file counts for the group's host unit. And while that layer is open every
    save is measured by group where a group has the file (product_shared.measure)."""
    from . import product_shared
    from .authoring import saved
    original = product_drafts.of_job(ctx.config, ctx.worktree)
    record = saved(ctx, start)[0] if start else None
    held = record["archive"]["files"] if record else {}
    earlier = (record["made"].get(ADDED) or {}) if record else {}
    ids = call_units(ctx, plan, asked) if asked else []
    shared = product_shared.group(ctx.state, asked.get("passages")) if asked else None
    known, added, unnamed = original.names(), {}, []
    for name in candidate_files(authoring):
        if name in known:
            continue
        if name in earlier:
            added[name] = earlier[name]
        elif name in held or not ids:
            unnamed.append(name)
        else:
            added[name] = shared["host"] if shared else ids[0]
    if unnamed and not ids:
        for reference in reversed(ledger.recorded(ctx.state.history, ctx.state.progress)):
            said = (ledger._content(ctx.job_dir, reference).get("made") or {}).get(ADDED) or {}
            added.update({name: said[name] for name in unnamed if name in said and name not in added})
    unit = product_drafts.unit_files(plan, asked.get("scope"), asked.get("capabilities")) if asked else None
    if shared is not None:
        unit = {*shared["files"], shared["file"]}
    elif unit is not None:
        unit = set(unit) | {name for name, owner in added.items() if owner in ids}
    figures = before(ctx, plan) if measure else None
    if figures is not None:
        units, sizes, counted = product_shared.measure(
            ctx.state, {name: sorted(paths) for name, paths in unit_paths(plan).items()}, figures["sizes"], added)
    return {"original": original, "held": held if record else None,
            "held_modes": record["archive"]["modes"] if record else None, "unit": unit, "added": added,
            "only": shared is not None, "sources": product_shared.sources(ctx.state),
            "measure": None if figures is None else {
                "units": units, "added": counted, "before": sizes, "kept": figures["kept"]}}


def judge(root, product, kept=()):
    """What a product job refuses of the drafts in ``root``, for a save that integrates nothing (an
    implementation workspace's): ``(problems, details)`` as rewrite.integrate finds them for the same
    drafts with ``product`` (rules): the rules of single files, and where none refuses, the measure
    of each unit's information."""
    files = candidate_files(root)
    found = product_drafts.problems(
        root, files, product["original"], held=product.get("held"), unit=product.get("unit"), kept=kept,
        modes={name: (Path(root) / name).stat().st_mode & 0o777 for name in files},
        held_modes=product.get("held_modes"), added=product.get("added"), only=bool(product.get("only")),
        sources=product.get("sources"))
    measure, details = product.get("measure"), {}
    if measure and not found:
        over = product_drafts.grown(product_drafts.unit_information(root, files, measure["units"], measure.get("added"),
                                                                    measure.get("kept", kept)), measure["before"])
        if over:
            found[product_drafts.UNIT_GREW] = sorted(over)
            details = {name: product_drafts.grew(*figures) for name, figures in over.items()}
    return found, details


def workspace_request(state, workspace_id):
    """The request of the newest author call that the job's journal holds for the implementation
    workspace ``workspace_id``, or None: run_workspace_agents names the workspace in its request, a
    parallel group's result says which of its requests ran there. Read from the journal and never
    from the workspace, which its author can write: it says whose unit the workspace's drafts are
    where a save of them names no request (save_workspace_candidate)."""
    for op in reversed(state.history):
        params, result = op.get("params") or {}, op.get("result") or {}
        asked = params.get("requests") if isinstance(params.get("requests"), list) else []
        found = None
        if op.get("tool") == "run_workspace_agents":
            found = next((item for item in asked if isinstance(item, dict) and item.get("workspace_id") == workspace_id), None)
        elif op.get("tool") == "run_parallel_agents":
            entry = next((item for item in result.get("requests") or () if isinstance(item, dict)
                          and item.get("workspace_id") == workspace_id), None)
            number = (entry or {}).get("request")
            found = asked[number - 1] if isinstance(number, int) and 0 < number <= len(asked) else None
        if isinstance(found, dict):
            return found
    return None


def only_parts(ctx, authoring, current, copied):
    """Before a merge of a product job is saved: bring every draft that the merge did not copy
    (``copied``) back to what the job's current candidate holds (``current``: its id), and return
    those paths, sorted. A merge names no unit, so drafts that it left in place would be taken
    unjudged: those of a save that was refused for what its author changed outside its unit were
    taken by the next merge over them."""
    from .authoring import saved
    record, archive = saved(ctx, current)
    held = record["archive"]
    drafts = stages.generated_files(authoring)
    differing, removed = product_drafts.changed(
        drafts, held["files"], {name: (Path(authoring) / name).stat().st_mode & 0o777 for name in drafts},
        held["modes"])
    stray = sorted((set(differing) | set(removed)) - set(copied))
    put_back(authoring, archive, held["files"], stray)
    return stray


def heal_kept(ctx, authoring, kept):
    """Put the original's back wherever the drafts in ``authoring`` do not hold a kept file (``kept``)
    as the job's worktree holds it, bytes and mode, and return those paths, sorted. A product job's
    workspace holds the kept files, because its author builds and runs there; the candidate's are the
    original's whatever a draft is (rewrite.integrate leaves a draft at a kept path out), so the drafts
    are brought back to them before they are archived: the next workspace made of that archive builds
    with what the candidate holds. A kept file the worktree does not hold is left as it is.

    Nothing is read, removed or written through a link. The drafts are an author's, and a directory
    of theirs that is a link would lead the verifier's hands out of the workspace, so a path is
    followed part by part, in the workspace and in the worktree alike: one below a directory that is
    a link, or below what is no directory, is left alone (the save that follows refuses the link
    itself: rewrite.integrate, ``symbolic_link``), and so is one at which a directory or anything
    else stands that is neither a file nor a link. A link at the path itself is removed and never
    followed, and a file is removed before the original's is copied, so a file's second name
    elsewhere is not written through."""
    def below(root, name):
        # The path of ``name`` below ``root`` when every directory on the way that exists is a directory of
        # its own (no link), else None; None too for a name that would not stay below ``root``.
        parts = Path(name).parts
        if not parts or Path(name).is_absolute() or ".." in parts:
            return None
        place = Path(root)
        for part in parts[:-1]:
            place = place / part
            if place.is_symlink() or (place.exists() and not place.is_dir()):
                return None
        return place / parts[-1]

    healed = []
    for name in sorted(kept):
        source, target = below(ctx.worktree, name), below(authoring, name)
        if source is None or target is None or source.is_symlink() or not source.is_file():
            continue
        if target.is_symlink():
            target.unlink()  # the link itself: what it names is not touched
        elif target.is_file():
            if (target.stat().st_mode & 0o777 == source.stat().st_mode & 0o777
                    and target.read_bytes() == source.read_bytes()):
                continue  # as the worktree holds it
            target.unlink()  # never written in place
        elif target.exists():
            continue  # a directory, a pipe: the original's file is put neither into it nor over it
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target, follow_symlinks=False)
        healed.append(name)
    return healed


def _record(ctx, name, default):
    """What the job's freeze left under ``name`` in DIRECTORY, or ``default`` where it left nothing
    readable of ``default``'s kind (a job that recorded no render has none of these files)."""
    try:
        value = json.loads((ctx.job_dir / DIRECTORY / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default
    return value if isinstance(value, type(default)) else default


def call_units(ctx, plan, asked):
    """The unit ids a call's request ``asked`` is for: its scope's capabilities, else the capabilities
    it names; [] for a call that names neither (the whole selection)."""
    if asked.get("scope"):
        from ..scopes import find
        found = find(plan, asked["scope"])
        if found is not None:
            return list(found["capabilities"])
    return list(asked.get("capabilities") or [])


def visual_bounds(sealed):
    """What a job that compares visually holds the pictures of a candidate to, as an author is told
    it (feedback.product.bounds): {"version": the version of the fixed bounds, "figures": {figure:
    its bound}}, read from the product contract ``sealed`` as the freeze left it. A figure's bound
    is the narrowest among the outputs of the sealed commands (the reference's ``visual``, each
    output's ``limits``: wider than the version's where the original's own renders differ by more;
    a limit a command is not held to, the quick command's flicker, is no bound and is left out),
    so what an author keeps within holds for every output. None for a job that does not compare
    visually, and for a contract that does not read as one that does: its authors are told what an
    exact comparison's are."""
    from .. import product_contract, product_result
    try:
        accepted = product_contract.acceptance(sealed)
    except ValueError:
        return None
    if accepted["mode"] != "visual":
        return None
    found = {}
    commands = sealed.get("commands") if isinstance(sealed.get("commands"), dict) else {}
    for command in commands.values():
        reference = command.get("reference") if isinstance(command, dict) else None
        outputs = reference.get("visual") if isinstance(reference, dict) and isinstance(reference.get("visual"), dict) else {}
        for entry in outputs.values():
            limits = entry.get("limits") if isinstance(entry, dict) and isinstance(entry.get("limits"), dict) else {}
            for name, limit in limits.items():
                if isinstance(limit, dict) and limit.get("unheld"):
                    continue  # measured at this command and not held (product_visual.UNHELD): no bound of it
                bound = limit.get("bound") if isinstance(limit, dict) else None
                if type(bound) in (int, float) and bound > 0:
                    found[name] = min(found.get(name, bound), bound)
    return {"version": accepted["bounds"], "figures": {name: found[name] for name, _ in product_result.VISUAL if name in found}}


def _most(verdicts):
    """Of a row's verdicts in a job that compares visually ({output: product_visual.judge's answer}),
    what the output that used the largest share of a bound says: {"share", "worst"}, or None
    where no output was measured."""
    measured = [verdict for verdict in verdicts.values() if isinstance(verdict, dict)
                and type(verdict.get("share")) in (int, float)] if isinstance(verdicts, dict) else []
    if not measured:
        return None
    most = max(measured, key=lambda verdict: verdict["share"])
    return {"share": most["share"], **({"worst": most["worst"]} if isinstance(most.get("worst"), str) else {})}


def used(ctx):
    """feedback.product.used in a job that compares visually: what the candidate a call starts from
    uses of the bounds already, by the newest comparison of that code on record (ledger.current):
    each declared command whose pictures lie within the bounds without its film being the
    original's, with the largest share of a bound it uses and the figure that share is of. [] where
    no comparison of this code is on record, or every command's film is the original's. Numbers
    and a figure's name: nothing of a reference, and no row of a hidden value."""
    from .. import product_space
    _, observed = ledger.current(ctx.state, OBSERVATION)
    rows = [row for row in (observed.get("commands") or () if isinstance(observed, dict) else ()) if isinstance(row, dict)]
    found = []
    for row in rows:
        most = _most((row.get("difference") or {}).get("visual")) if row.get("status") == "within_bounds" \
            and row.get("tier") != product_space.TIER and isinstance(row.get("difference"), dict) else None
        if most:
            found.append({**{key: row[key] for key in ("id", "tier") if key in row}, **most})
    return found


def note(visual=False):
    """feedback.product.note: what the fields of a product job's feedback hold, for a job that
    compares visually (``visual``) or for any other. One entry of the catalogue
    (author.product.feedback) with two places that are filled: what the job counted of the code
    that did not run (author.product.feedback.unrun), which a call is told however its job
    compares, so both are told what it is in the same words; and how the job compares
    (author.product.feedback.match; in a job that compares visually
    author.product.feedback.match.visual, with the bounds and what is used of them). A sentence
    that both jobs read stands once, in the entry."""
    return prompts.render(
        "author.product.feedback", unrun=prompts.text("author.product.feedback.unrun"),
        match=prompts.text("author.product.feedback.match.visual" if visual else "author.product.feedback.match"))


def first_recorded(ctx, sealed, graph):
    """The number that the first step of ``graph`` (the graph on record: the quick command's own, with
    its own numbers from 0) has among the numbers of a unit's ``replay``.

    Where a block declares several commands the freeze cuts the units from the graphs of all of
    them put together in the block's order, and product_trace.combine numbers the steps through:
    a step of a command is its own number plus the steps of the commands declared before it. So a
    unit's ``replay`` agrees with the graph on record only where the quick command is declared
    first. Read without this, a unit of a block that declares its film first is given the quick
    command's steps that happen to carry the film's numbers, and the quick command's own are not
    found. The answer is the number to take off: the steps of the commands declared before the
    graph's own, counted in the graphs the freeze kept for each; 0 where the units were cut from
    the one graph (one declared command, or a declared command whose render left no graph: the
    freeze's own rule)."""
    from . import product as reference
    declared = [command.get("id") for command in (sealed.get("block") or {}).get("commands") or ()
                if isinstance(command, dict)]
    own = graph.get("command")
    if len(declared) < 2 or own not in declared:
        return 0
    counts = []
    for name in declared:
        steps = _record(ctx, "/".join((reference.REFERENCE, str(name), GRAPH)), {}).get("steps")
        if not isinstance(steps, list):
            return 0
        counts.append(len(steps))
    return sum(counts[:declared.index(own)])


def added_now(ctx):
    """{path: unit} of the files the job's current candidate holds that the original does not, as its
    record counts them for units (ADDED); {} before the first candidate."""
    from .authoring import saved
    current = ledger.candidate(ctx.state)
    return dict((saved(ctx, current)[0].get("made") or {}).get(ADDED) or {}) if current else {}


def told(ctx, plan, asked, authoring):
    """feedback.product of the call ``asked``: its unit (ids and files, those that earlier calls added
    for the unit among them; and where the job counted what
    ran in a render of the original, the functions of those files that did not run, ``unrun``, the
    ranges of their lines that did not, ``unrun_lines``, as the files stand for the call, and
    the files of which nothing can be said, ``unknown``), the recorded commands that make the
    unit's part of the product, the segments they feed, the groups of files with the same bytes
    that hold a file of the unit, and how the job compares. Read from what the freeze left (units,
    graph, segments, the sealed product contract) and from the counting render's record, each
    where it is there: a job that recorded no render gives a call its unit and the duplicates alone. Of a segment an author is told its id,
    the output it is a part of and its frames; never its digest, and nothing else of a reference.

    A call for a group of repeated passages is told none of what the job counted (no ``unrun``, no
    ``unrun_lines``, no ``unknown``): it moves text into one file and reduces nothing, as its own
    note says, and a hint of what never ran is for a call that may take code out.

    A job that compares visually (the sealed contract's acceptance) says so (``match``: visual), with
    what its pictures are held to (``bounds``: visual_bounds) and what the candidate the call starts
    from uses of that already (``used``), and its note says so in the place where another job's
    says how it compares. Every other job's feedback is what it was, field for field. Either note
    says the same of every other field, and of what the job counted (``note``)."""
    from . import product_shared
    ids = call_units(ctx, plan, asked)
    files = product_drafts.unit_files(plan, asked.get("scope"), asked.get("capabilities"))
    sealed = _record(ctx, CONTRACT, {})
    bounds = visual_bounds(sealed)
    product = {"note": note(bool(bounds))}
    shared, between = product_shared.group(ctx.state, asked.get("passages")), []
    if shared is not None:
        # A call for a group of repeated passages: what it may change is the group's files and the one new file
        # (unit.files says so, as for every call), and passages says what the call is for and where the passages are.
        files = {*shared["files"], shared["file"]}
        product["passages"] = product_shared.told(ctx, shared)
    elif files is not None:
        # The files that calls added for this call's units are the call's to change too (rules): what a unit's
        # earlier call added, and for the host of a group of repeated passages the file they were moved into.
        added = {name: owner for name, owner in added_now(ctx).items() if (Path(authoring) / name).is_file()}
        files = set(files) | {name for name, owner in added.items() if owner in ids}
        # And the shared files of the groups this call's units are in, whosever they are: the host is told which
        # units use its file, every other unit that the file is not its to change (product_other_unit refuses it).
        between = [{"file": name, "unit": added[name], "units": units}
                   for name, units in sorted(product_shared.used(ctx.state, ids).items()) if name in added]
    if files is not None:
        # A call for a group of repeated passages moves text and reduces nothing (its note says so): what the job
        # counted of the code that never ran is for the calls that may take code out, and it is told none of it.
        hints = _record(ctx, COVERAGE, {}) if shared is None else {}
        # (The copies that were merged, and the passages that were moved into a shared file, can only take a name
        # away: both are read where the counts name a function.)
        product["unit"] = {"ids": ids, "files": sorted(files),
                           **unrun(hints, files, merged_copies(ctx.state) if hints.get("unrun") else None,
                                   moved_out(ctx, hints, files, authoring) if hints.get("unrun") else None)}
        product["unit"].update(unrun_lines(ctx, hints, files, authoring))
        if shared is None and between:
            product["unit"]["shared"] = between
    units = {unit.get("id"): unit for unit in _record(ctx, UNITS, []) if isinstance(unit, dict)}
    mine = [units[name] for name in ids if name in units]
    if files is not None and not mine:  # units named otherwise than the plan's capabilities: by the files they own
        mine = [unit for unit in units.values() if files & set(unit.get("files") or ())]
    # A unit's replay numbers the steps of every declared command through; the graph and the segments on record
    # are one command's own, numbered from 0 (first_recorded).
    graph = _record(ctx, GRAPH, {})
    first = first_recorded(ctx, sealed, graph)
    wanted = {step - first for unit in mine for step in unit.get("replay") or () if type(step) is int and step >= first}
    steps = [step for step in graph.get("steps") or () if isinstance(step, dict) and step.get("id") in wanted]
    if steps:
        private = _private(ctx)
        product["replay"] = [{"step": step["id"], "cwd": step.get("cwd") or ".",
                              "commands": [shown(words, private) for words in step.get("commands") or [] if isinstance(words, list)],
                              **recorded(step, graph, private, sealed)}
                             for step in steps[:MAX_REPLAY]]
        if len(steps) > MAX_REPLAY:
            product["replay_more"] = len(steps) - MAX_REPLAY
    segments = [segment for segment in _record(ctx, SEGMENTS, []) if isinstance(segment, dict) and (
        segment.get("step") in wanted or files is not None and files & set(segment.get("sources") or ()))]
    if segments:
        product["segments"] = [{"id": segment.get("id"), "output": segment.get("output"), "frames": segment.get("frames")}
                               for segment in segments[:MAX_SEGMENTS]]
        if len(segments) > MAX_SEGMENTS:
            product["segments_more"] = len(segments) - MAX_SEGMENTS
    groups = duplicates(authoring, files, kept_files(plan))
    if groups:
        product["duplicates"] = groups[:MAX_DUPLICATES]
    match = sealed.get("match")
    if bounds:
        product.update(match="visual", bounds=bounds)
        already = used(ctx)
        if already:
            product["used"] = already
    elif match in ("exact", "tolerance"):
        product["match"] = match
    return product


def recorded(step, graph, private, sealed):
    """{"recorded": ...} of one step of the recorded render ``graph``: what the author's replay command
    (product_segments.workspace, ``nanolize product-replay``) reads of the step beside the words the
    feedback lists::

        {"runs": [of each command, in the order of the words: {"program", "cwd", "stdin", "stdout", "stderr",
                   "after", "exit", "env": {"set", "unset", "untold", "untold_more"}}],
         "channels": the step's own (a pipe, a file of the tree with how it was opened),
         "writes": the files the step wrote last and did not read, MAX_NAMED of them at most ("writes_more"),
         "under": ["build", its place in the block's list] | ["command", its id]}

    {} for a step the recording cannot run on its own, which the command then says of it: the
    graph keeps no commands to start (a job that recorded less), the graph says so itself
    (``replayable``), or a word of its commands names a place of the job's own and is not told
    (shown).

    No value of a variable of the original's render is in it. A step ran in its launcher's
    environment with some variables of its own: the first is the job's (the machine's, the
    sandbox's, the owner's), and ``under`` names only whose declared environment the replay lays
    over the author's own, which the workspace's contract states. Of the second the graph keeps
    the values (``env.set``), and they are what the project's launcher made of its environment:
    ``untold`` gives their names, MAX_UNTOLD at most. Only a value that is a path of the tree and
    nothing else (the directory a shell was in) is given, as the place of the author's workspace
    it is. A program that lies in a place of the job's own is not named: the command's first word
    is then looked for where the replay runs."""
    from .. import product_trace
    runs, commands = step.get("runs"), step.get("commands")
    if not isinstance(runs, list) or not runs or not isinstance(commands, list) or len(runs) != len(commands) \
            or not all(isinstance(run, dict) for run in runs) or not step.get("replayable", True) \
            or not all(isinstance(words, list) and shown(words, private) == words for words in commands):
        return {}
    top = product_trace.ROOT

    def of_tree(value):
        return isinstance(value, str) and (value == top or value.startswith(top + "/")) \
            and value.count(top) == 1 and os.pathsep not in value
    told = []
    for run in runs:
        env = run.get("env") if isinstance(run.get("env"), dict) else {}
        given = env.get("set") if isinstance(env.get("set"), dict) else {}
        untold = sorted(name for name, value in given.items() if not of_tree(value))
        program = run.get("program") or ""
        told.append({"program": "" if any(path and path in program for path in private) else program,
                     **{key: run.get(key) for key in ("cwd", "stdin", "stdout", "stderr")},
                     "after": list(run.get("after") or ()), "exit": run.get("exit"),
                     "env": {"set": {name: value for name, value in given.items() if of_tree(value)},
                             "unset": list(env.get("unset") or ()), "untold": untold[:MAX_UNTOLD],
                             **({"untold_more": len(untold) - MAX_UNTOLD} if len(untold) > MAX_UNTOLD else {})}})
    made, reads = graph.get("made") if isinstance(graph.get("made"), dict) else {}, set(step.get("reads") or ())
    mine = [name for name in step.get("writes") or ()
            if (made.get(name) or {}).get("step") == step.get("id") and name not in reads]
    # Whose declared environment the step's launcher had: the logs of a graph are the build steps', in the
    # block's order, and then the command's (product_runs: one log a step, the command's last).
    logs, log = len(graph.get("launchers") or ()), step.get("log", 0)
    builds = len((sealed.get("block") or {}).get("build") or ())
    under = (["command", graph["command"]] if log == logs - 1 and isinstance(graph.get("command"), str)
             else ["build", log] if logs == builds + 1 and type(log) is int and 0 <= log < builds else None)
    return {"recorded": {"runs": told, "channels": [dict(channel) for channel in step.get("channels") or ()
                                                    if isinstance(channel, dict)],
                         "writes": mine[:MAX_NAMED], **({"writes_more": len(mine) - MAX_NAMED} if len(mine) > MAX_NAMED else {}),
                         **({"under": under} if under else {})}}


def _private(ctx):
    """The places a product job keeps from its renders and from its authors, by their real names: the
    job's state with the jobs beside it and the original's checkout (job_tools.product._private),
    and the job's own directory in any case."""
    from . import product as reference
    try:
        found = reference._private(ctx.config)
    except (OSError, ValueError, KeyError, RuntimeError):
        found = []
    return sorted({str(ctx.job_dir), *found}, key=len, reverse=True)


def _places(ctx):
    """_private(ctx), and each of those places by its other name too, where the job's own directory
    or a path of its configuration names it otherwise than by its real name (through a link, the
    state above a job's directory among them): what a command printed can hold either. The longest
    first. A place named in a third way (by a path with "..", by another link) is not among them."""
    real = _private(ctx)
    named = {str(ctx.job_dir), *(value for value in dict(ctx.config or {}).values()
                                 if isinstance(value, str) and os.path.isabs(value))}
    other = set()
    for name in named:
        for place in (Path(name), *Path(name).parents):
            try:
                resolved = os.path.realpath(place)
            except (OSError, ValueError):
                continue
            if resolved in real and str(place) != resolved:
                other.add(str(place))
    return sorted({*real, *other}, key=len, reverse=True)


def shown(words, private):
    """The words of one recorded command as an author is told them. The trace writes the words that
    lie in the traced tree relative to it; a word that names a place of the job's own (``private``:
    the job's directory, its state, the original's checkout) is not told, in whatever form it
    stands in the word (alone, after an equals sign): NOT_SHOWN stands in its place."""
    return [NOT_SHOWN if isinstance(word, str) and any(path and path in word for path in private) else word for word in words]


def _clean(text, private):
    """``text`` (a line a command printed, an error's sentence) without the places of the job. The
    command ran in a fresh export, and its words can name where that was: a path into the export's
    tree is told as the author's workspace has it (relative to the tree's top; the tree itself as
    "."), so that a line that names a file names the author's own. NOT_SHOWN stands, from the
    place's name to the end of its word, for everything else of an export's directory, for a path
    that leaves the tree by "..", and for each place of ``private``. A place is taken where it
    begins a path (_BEGINS: a word's edge, or behind a flag of one letter or an @ at one), never
    inside another path's word: ``lib/app/scene.py`` keeps its name where the original is checked
    out at ``/app``, and ``-I/app/include`` does not."""
    from .. import product_runs as runs
    tree = _BEGINS + _DOWN + _NAME + "/+" + re.escape(runs.TREE)
    text = re.sub(tree + r"/+(?!\.\.(?![\w.-]))(?=[^\s'\"/])", "", text)  # a file of the tree: its path in the tree
    text = re.sub(tree + r"/*(?![\w./-])", ".", text)  # the tree itself
    text = re.sub(_BEGINS + _DOWN + _NAME + r"(?![\w.-])" + _REST, NOT_SHOWN, text)  # the rest of the export's directory
    for path in private:
        if path:
            text = re.sub(_BEGINS + "/*" + re.escape(path) + r"(?![\w.@%~+-])" + _REST, NOT_SHOWN, text)
    return text


def _told(line, private):
    """One line of what a command printed as it is told: without what a person does not see in it
    (_SEQUENCE, _UNSEEN; a control character is a space), without the places of the job (_clean),
    its white space single."""
    return " ".join(_clean(_CONTROL.sub(" ", _UNSEEN.sub("", _SEQUENCE.sub("", line))), private).split())


def _short(line):
    """``line`` in LINE characters at most: of a longer one its beginning and its end, MORE between."""
    return line if len(line) <= LINE else line[:LINE // 2 - 1] + " " + MORE + " " + line[-(LINE - LINE // 2 - 2):]


def _last_lines(text, private):
    """The last LINES lines of one stream of a command, as its record keeps the stream's end (no
    more of ``text`` is read than a record keeps: product_runs.TAIL characters), each as _told
    tells it and in LINE characters at most (_short). A line is what a line break ends; of a line
    that was rewritten in place (carriage returns: a progress display) its last state alone
    counts, so that a display does not fill the lines. Where the record cut the stream at its head
    the first line can begin anywhere, in the middle of a path too: it is left out where there
    are other lines, and where it is the only one it is told as its end, with MORE before it."""
    from .. import product_runs as runs
    text = text[-runs.TAIL:]
    headless = len(text) >= runs.TAIL  # as long as a record keeps a stream at most: taken for one that was cut
    found = [(_told(line.rstrip("\r").rsplit("\r", 1)[-1], private), headless and number == 0)
             for number, line in enumerate(text.split("\n"))]
    found = [(line, cut) for line, cut in found if line]
    if len(found) > 1 and found[0][1]:
        found = found[1:]
    return [MORE + line[-(LINE - 1):] if cut else _short(line) for line, cut in found[-LINES:]]


def printed(tail, private):
    """Of what a command that failed in a comparison printed on the candidate (the observation's
    ``tails`` of that command: {"stdout", "stderr"}, the end of each stream), what a repair is
    told: ``stderr`` and ``stdout``, each where the command wrote anything to it, the lines of
    _last_lines. Both, because a program can report on either: a warning on its error stream does not
    hide an error on its output. {} where it printed nothing. What is told is the project's own
    words about its run on the candidate: data, and nothing of the reference."""
    found = {}
    for stream in ("stderr", "stdout"):
        text = tail.get(stream) if isinstance(tail, dict) else None
        lines = _last_lines(text, private) if isinstance(text, str) else []
        if lines:
            found[stream] = lines
    return found


def failed(row, tail, end, private):
    """What a repair is told of a declared command that failed on the candidate, beside its id, tier
    and status, from its ``row`` of the comparison, what its run printed (``tail``: printed) and
    what its record says of how it ended (``end``: the observation's ``ended`` of that command,
    job_tools.product._end; None of an observation that has none).

    ``reason``, one of ENDED, where the job knows how it ended: "failed", the command's own failing
    exit; "timed_out", the job ended it at the command's time limit; "over_limit", the job ended
    it for a limit it passed (``limit``: which, where the record names it); "output_missing", it
    ended and a declared output is none (``missing``: each path with why, MAX_NAMED at most);
    "not_started", its program could not be started in the candidate (``error``: the first line
    of why, cleaned and bounded like a printed line). So the lines of a run the job ended are not
    read as a failure's cause. ``cut``: True where the run printed more than the job keeps of a
    run's output, so that the lines are the last of what was kept and not of the run."""
    from .. import product_runs as runs
    end = end if isinstance(end, dict) else {}
    reason = "not_started" if end.get("reason") == "not_started" else row.get("reason")
    told = {"reason": reason} if reason in ENDED else {}
    limit = end.get("limit")
    if reason == "over_limit" and isinstance(limit, dict) and isinstance(limit.get("kind"), str):
        told["limit"] = _short(_told(limit["kind"], private))
    if reason == "output_missing":
        missing = [{"path": _short(_told(entry["path"], private)),
                    **({"why": entry["why"]} if entry.get("why") in runs.NOT_MADE else {})}
                   for entry in end.get("missing") or () if isinstance(entry, dict) and isinstance(entry.get("path"), str)]
        if missing:
            told["missing"] = missing[:MAX_NAMED]
    if reason == "not_started" and isinstance(end.get("error"), str):
        error = next((line for line in (_told(line, private) for line in end["error"].split("\n")) if line), None)
        if error:
            told["error"] = _short(error)
    lines = printed(tail, private)
    told.update(lines)
    if lines and end.get("output_truncated") is True:
        told["cut"] = True
    return told


def merged_copies(state):
    """``{a file: the copies of it that a merge of identical files made a line that includes it}``, of
    every such merge the job made: what merge_identical_files answered as ``includes``, read from the
    journal and, for a candidate of that step that no journal line names (the line was lost), from
    the candidate's own record, which holds the same. A file that was replaced after copies had
    been merged into it hands them on to the file it includes: a copy of a copy is among them.

    The counting render ran the original, where a copy was a file of its own with counts of its
    own; since the merge, what ran through the copy runs in the file it includes. A merge counts
    here also where its copy was put back since: what a call is told of a file can only become
    less by the counts of one more file."""
    history = getattr(state, "history", None)
    if history is None:
        return {}  # (no job's state to read: no merge is known)
    said = [(op.get("result") or {}).get("includes") for op in history
            if op.get("tool") == "merge_identical_files" and op.get("status") == "ok"]
    named = {item["id"] for item in ledger.index(history)}
    for item in ledger.recorded(history, state.progress):
        if item["id"] not in named:
            made = ledger._content(state.job_dir, item).get("made")
            if isinstance(made, dict) and made.get("by") == "copies":
                said.append(made.get("includes"))
    into = {}
    for includes in said:
        for copy, kept in includes.items() if isinstance(includes, dict) else ():
            if isinstance(copy, str) and isinstance(kept, str) and copy != kept:
                into.setdefault(kept, set()).add(copy)
    found = {}
    for kept in into:
        reached, queue = set(), [kept]
        while queue:
            for copy in into.get(queue.pop(), ()):
                if copy != kept and copy not in reached:
                    reached.add(copy)
                    queue.append(copy)
        found[kept] = sorted(reached)
    return found


def moved_out(ctx, hints, files, authoring):
    """``{file: {(name, line)}}``: the functions the counts name of a file of ``files`` that do not
    begin in that file any more, for the files a step took repeated passages out of (PASSAGES: a
    group's ``files``). Such a function stands in the group's shared file now, where the other
    files of the group include it and their programs run it: named by the path it had in the
    original, it would read as code no render runs.

    A function begins in the file where the text of its first line (the original's line the
    counts name it by) still stands in the drafts ``authoring``. One whose line is not known, is
    no line of the original's file or is too short to be looked for by (product_coverage.SEED),
    and every function of a file whose original or draft cannot be read, is answered as moved:
    nothing says where it stands. Nothing is read for a file that is in no group."""
    from .. import product_coverage
    named = hints.get("unrun") if isinstance(hints.get("unrun"), dict) else {}
    record = _record(ctx, PASSAGES, {})
    members = {name for group in (record.get("groups") or () if isinstance(record, dict) else ()) if isinstance(group, dict)
               for name in group.get("files") or () if isinstance(name, str)}
    wanted = sorted(name for name in files if name in members and isinstance(named.get(name), list) and named[name])
    if not wanted:
        return {}
    try:
        original = product_drafts.of_job(ctx.config, ctx.worktree)
        names = original.names()
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError):
        original, names = None, ()
    moved = {}
    for name in wanted:
        functions = {(item["name"], item["line"] if type(item.get("line")) is int else None) for item in named[name]
                     if isinstance(item, dict) and isinstance(item.get("name"), str)}
        then = now = None
        if name in names:
            try:
                then, now = _lines(original.read(name)), _lines((Path(authoring) / name).read_bytes())
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                then = now = None
        if then is None or now is None:
            moved[name] = functions
            continue
        standing = {line.strip() for line in now}
        moved[name] = {(function, line) for function, line in functions
                       if line is None or not 1 <= line <= len(then) or len(then[line - 1].strip()) < product_coverage.SEED
                       or then[line - 1].strip() not in standing}
    return moved


def unrun(hints, files, copies=None, moved=None):
    """What a call is told of the functions of its unit's ``files`` that did not run when the job
    rendered the original by the commands that are delivered, with its code counting (``hints``:
    product_coverage's answer, as the job keeps it): ``{"unrun": {file: [names]}, "unknown": [files]}``, each only where it names
    something. A name and no line here: a line is a place in the original's file, which the call's
    own changes move (``unrun_lines`` tells lines, where they stand now and with their text). A file
    the render neither compiled nor loaded, or of a language nothing counts for, is ``unknown``: of
    it the job says nothing, which is not that everything ran.

    ``copies``: merged_copies' answer. The counts are of the original's files, where a copy that
    was merged into a file since was a file of its own: what ran through the copy then runs in the
    file now. So a function of such a file is named only where the counts name it, by the same
    name at the same line, of every copy too. A copy the counts name no function of (all of them
    ran there, or nothing is known of it: nothing tells which) leaves none of the file's named.

    ``moved``: moved_out's answer, the functions that do not begin in their file any more because
    a step moved them into a file several units share: none of them is named."""
    named = hints.get("unrun") if isinstance(hints.get("unrun"), dict) else {}

    def never(name):
        """The functions the counts name of the file ``name``, each as (its name, its line where it is a number)."""
        return [(item["name"], item["line"] if type(item.get("line")) is int else None) for item in named[name]
                if isinstance(item, dict) and isinstance(item.get("name"), str)] if isinstance(named.get(name), list) else []
    through = {name: [set(never(copy)) for copy in (copies or {}).get(name) or ()] for name in files}
    found = {name: [function for function, line in never(name) if all((function, line) in other for other in through[name])
                    and (function, line) not in ((moved or {}).get(name) or ())]
             for name in sorted(files)}
    found = {name: names[:MAX_UNRUN] for name, names in found.items() if names}
    unknown = sorted(name for name in hints.get("nothing_for") or () if name in files) if isinstance(
        hints.get("nothing_for"), list) else []
    return {**({"unrun": found} if found else {}), **({"unknown": unknown} if unknown else {})}


def _lines(data):
    """The lines of a file's bytes as text, or None for a file that is not there or too large to look through.
    Numbered as the compilers number them, whose counts these lines are told by (product_coverage.numbered)."""
    from .. import product_coverage
    if data is None or len(data) > MAX_TEXT:
        return None
    return product_coverage.numbered(data)


def unrun_lines(ctx, hints, files, authoring):
    """What a call is told of the LINES of its unit's ``files`` that never ran when the job rendered
    the original with its code counting (``hints``: what collect_product_coverage kept; its
    ``lines`` are of the original's files): lines_told's answer, read against the original's commit,
    what a later step recorded of the files it made (PASSAGES) and the copies that were merged into
    a file since (merged_copies). Nothing where the original cannot be read."""
    if not isinstance(hints.get("lines"), dict) or not hints["lines"]:
        return {}
    try:
        original = product_drafts.of_job(ctx.config, ctx.worktree)
        original.names()
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError):
        return {}  # (a git that ran out of its time among them: a hint never fails the call it is for)
    return lines_told(hints, files, authoring, original, _record(ctx, PASSAGES, {}), merged_copies(ctx.state))


def lines_told(hints, files, authoring, original, passages=None, copies=None):
    """``{"unrun_lines": {file: [{"lines": [first, last], "text": [...]} | {"lines": [first, last],
    "first": ..., "last": ...}]}, "unrun_lines_more": {file: how many ranges are not told}}``, each
    only where it names something (product_coverage.told), for the ``files`` of a call. The numbers
    are those of the file as it stands in ``authoring``, the drafts the call starts from, and every
    range carries text of its lines: the call's own changes move a number, and the text is found
    again. ``original``: the files of the original's commit (product_drafts.Original).

    A range is found in the file as it stands by its text (product_coverage.placed), in the
    original's file of the same path and, for a file a later step made of passages of several
    files (``passages``: that step's record) or one the original does not hold, in the files it was
    made of: the call's own where no record names others. The copies that were merged into a file
    (``copies``: merged_copies' answer) were that file in the original under other names, each with
    counts of its own, and what ran through a copy then runs in the file that it includes now: a
    line of the file is told only where it ran neither in the file nor in one of its copies, and
    where nothing is kept of a copy's lines nothing is told of the file's.

    Of one file at most MAX_UNRUN_RANGES ranges
    are told and of one call MAX_UNRUN_RANGES_CALL, the longest of a file first; once a call has been
    told that many, its further files are not looked through. A passage that also stands
    in a file of which the job kept no lines (an object without counts, a file that render did not
    compile) is not told: there it may have run. And a line of a passage that stands in several
    of these files is told only where it never ran in each of them (product_coverage.placed): the
    host of a file that several units share is not told of code the other units' programs run."""
    from .. import product_coverage
    kept = hints.get("lines") if isinstance(hints.get("lines"), dict) else {}
    names = original.names()
    made = {}
    for group in (passages or {}).get("groups") or () if isinstance(passages, dict) else ():
        if isinstance(group, dict) and isinstance(group.get("file"), str) and isinstance(group.get("files"), list):
            made.setdefault(group["file"], set()).update(name for name in group["files"] if isinstance(name, str))
    texts = {}

    def then(name):
        """(the lines of the original's file ``name``, what is kept of its lines or None where nothing is),
        or None for a file the original does not hold or that cannot be read."""
        if name not in texts:
            lines = None
            if name in names:
                try:
                    lines = _lines(original.read(name))
                except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                    lines = None
            texts[name] = None if lines is None else (lines, kept[name] if isinstance(kept.get(name), dict) else None)
        return texts[name]

    told, more, left = {}, {}, MAX_UNRUN_RANGES_CALL
    for name in sorted(files):
        if left <= 0:
            break  # (looking through a file costs; of what is not looked through nothing is said)
        try:
            current = _lines((Path(authoring) / name).read_bytes())
        except OSError:
            continue
        if current is None:
            continue
        others = made.get(name) or (() if name in names else sorted(files))
        sources = [then(other) for other in [name, *sorted(other for other in others if other != name)] if other in names]
        through = [then(copy) for copy in sorted(set((copies or {}).get(name) or ()) - {name}) if copy in names]
        if through:
            # The copies that were merged into the file were the same file in the original, each counted in the
            # programs that read it: what is kept of all of them together is what several renders of one file
            # leave (product_coverage.union: a line ran where it ran in one of them; a copy nothing is kept of
            # leaves no lines). A copy that was another text then, or cannot be looked through, says nothing by
            # its numbers, and what ran through it is not known: nothing is told of the file.
            own = then(name) if name in names else None
            if own is None or any(copy is None or copy[0] != own[0] for copy in through):
                continue
            kept_of = product_coverage.union([{"lines": {name: entry} if entry is not None else {}}
                                              for entry in (own[1], *(entry for _, entry in through))])
            sources[0] = (own[0], kept_of["lines"].get(name))
        # A source nothing is kept of stays among them: a passage that stands in it too may have run there. And
        # where one of them cannot be looked through at all (it is too large, or cannot be read), nothing is told
        # of the file: what ran there is not known to stand in it or not.
        if None in sources or not any(entry is not None for _, entry in sources):
            continue
        said, beyond = product_coverage.told(current, sources, min(MAX_UNRUN_RANGES, left))
        left -= len(said)
        if said:
            told[name] = said
        if beyond:
            more[name] = beyond
    return {**({"unrun_lines": told} if told else {}), **({"unrun_lines_more": more} if more else {})}


def measured(block):
    """The commands of the normalized product ``block`` by which the original is rendered to count
    what ran, and the ids of those that are not: ([command], [id]).

    They are the commands a candidate is verified by and delivered with: every command of the tier
    ``full``, in the block's order. Code that only another size needs then shows as code that
    never ran, which is what a job that is held to that one size wants to hear. A ``probe`` is not
    among them where the block declares no ``space``, whatever it renders: a probe of a smaller
    size runs other code, and one that renders a sample of the frames at the same size runs less
    than the film. Where the block declares a ``space`` the job is held to several sizes, and the
    probe is a declared value of another size: it is measured too, after the others, and the hint
    is of all of them together (product_coverage.union). The hidden values the freeze drew from
    the space are never among them: they are kept from the authors, and a hint made of a render at
    one would tell of it.

    At most MAX_MEASURED: the later ones of that order are left out (the probe first of all)."""
    from .. import product_contract
    found = product_contract.commands(block, "full")
    if block.get("space"):
        found += product_contract.commands(block, "probe")
    return found[:MAX_MEASURED], [command["id"] for command in found[MAX_MEASURED:]]


def counting_seconds(block, sealed, command):
    """The seconds the render of the original by ``command`` that counts what ran may take at most,
    its export, its build and the reading of its counts with it: a time limit of this render's
    own, so that a hint never takes the time the job's work needs.

    COVERAGE_FACTOR times what the reference's render of the command took (the sealed contract
    ``sealed`` keeps the seconds of the command's run in the first render of the original:
    ``commands[id].reference.seconds``), the time limits of the block's build steps (no record of
    the job says what the build took, and each step is held to its own limit in any case), and
    COVERAGE_ALLOWANCE. Never more than a batch of the command is given without the counting: its
    export, the limits of the build and of the command, and the reading of what it wrote
    (product_runs.budget), which is also the answer where the contract names no seconds for the
    command. Inside that batch the command's run has what the batch has left, and not the
    command's own limit, which was declared for a run that counts nothing
    (product_runs._rendered): so the seconds answered here are the limit that ends a counting
    render, and the one its record names."""
    from .. import product_contract
    from .. import product_runs as runs
    built = sum(step.get("timeout") or product_contract.BUILD_TIMEOUT for step in block.get("build") or ())
    whole = runs.EXPORT_SECONDS + built + (command.get("timeout") or product_contract.TIMEOUT) + runs.FINGERPRINT_SECONDS
    known = (sealed.get("commands") if isinstance(sealed, dict) else None) or {}
    took = ((known.get(command["id"]) or {}).get("reference") or {}).get("seconds")
    if not ex._finite(took) or took <= 0:
        return whole
    return min(whole, built + COVERAGE_FACTOR * took + COVERAGE_ALLOWANCE)


def coverage_seconds(block, sealed):
    """The seconds collect_product_coverage may take at most in a job of the normalized product
    ``block`` with the sealed contract ``sealed`` (None: none is read): the limits of the renders
    it makes together (``measured``, ``counting_seconds``). What the job's order asks of the clock
    before it takes the step (strategies.product)."""
    return sum(counting_seconds(block, sealed, command) for command in measured(block)[0])


# How many authors of one group work at once where memory decides it (authors_fit, authors_at_once).
#
# An author of a product job renders the product itself, before its change and after each
# (author.product.running), and every author of a group does so on this machine, in the memory this process
# may use. That is pair.memory_gb as a job's worker reads it: the machine's memory, or less where a control
# group this process is in has a limit, which is how a scheduler's grant for a batch shows where the scheduler
# sets one. The scheduler's own variables for that grant do not reach a worker (execution.SYSTEM_ENV keeps none
# of them, and under their own names they would become requests of the scheduler commands a worker starts), so
# where a scheduler keeps a grant without a control group this process reads the machine's whole memory and a
# group is planned by that. Reaching the memory does not end
# one render: it ends the job. The job knows what ONE render of the original held when its reference was made
# (the sealed contract's ``memory_peak_mb`` of each command, product_runs: the sum over the render's processes
# at one moment), and plans a group by three numbers, which are these and no others:
#
# - RENDERS_SHARE of that memory is what the renders of a group's authors are planned into. The rest is the
#   reserve, for what the measure of a render does not hold: this process and its tools, every author's own
#   session, its builds, its encoder and its measuring, the pages of files the system keeps for all of
#   them (a batch's control group counts those too), and what any of them writes into a memory file system
#   (an author's session may have such a /tmp: what its render writes there is memory until it is removed).
# - RENDER_MARGIN times the measured peak is what one author is planned as. The peak is a sample of the
#   ORIGINAL's render (the step's launcher looks every two seconds, and a higher moment between two looks is
#   not in it), and an author renders its candidate, which need not hold what the original's render holds.
# - SPARE_RENDERS of the renders that this holds is no author's: the group is as wide as the rest.
#
# The plan is for ONE render an author at a time, which is what the authors' text asks for
# (author.product.running: other authors work on this machine, run one render at a time, stop only what you
# started). Nothing here holds
# an author to it, and the spare render is for ONE author that runs a second render beside its first all the
# same. It is no guarantee: where two or more authors of a group each run a second one, the job can still run
# out of memory (before they were told, one author of a real run had four at once). What lowers the use is
# the text; the width keeps authors that follow it inside a small machine. Planning two renders an author
# would halve the authors of a job on a large machine for a risk the text is there to take away.
RENDERS_SHARE = 0.9
RENDER_MARGIN = 1.25
SPARE_RENDERS = 1
NARROWED = "product_authors_narrowed"  # the code of a group's event where memory made the group narrower


def authors_fit(sealed, memory=None):
    """How many authors may render at once in the memory, for a job with the sealed product contract
    ``sealed``: {"fit": how many (0: none, as it is planned), "holds": how many renders the memory holds as
    they are planned, "spare": how many of those are no author's (SPARE_RENDERS; ``fit`` is ``holds`` less
    ``spare``, and never below 0), "command": the declared command whose render held most, "render_mb": what
    it held (the contract's ``memory_peak_mb``), "planned_mb": what one author is planned as (RENDER_MARGIN),
    "memory_mb": what this process may use, "renders_mb": what of it the renders are planned into
    (RENDERS_SHARE; ``holds`` is ``renders_mb`` // ``planned_mb``)}. ``memory``: the GiB this process may use
    (pair.memory_gb, read now unless given).

    None where nothing can be said, and a group is then as wide as its settings say: a job that was frozen
    without the measure (an older job; a system where a step's processes cannot be read; renders too short
    to be looked at), and a process whose memory cannot be read. An author may render any declared command,
    so the one that held most decides, whichever its tier.

    Not planned for, because nothing here knows it: in a job with a space an author may also render at any
    value its block allows (author.product.space), and such a render may hold more than any declared
    command's did (the hidden values' references keep no figure: it would tell the values apart). And the
    reference's processors are not read (its ``cpus``): a renderer that starts a worker for each processor
    holds more on a machine that has more of them than the reference's batch had. The figure itself is the
    sum of the render's processes' own figures (product_runs), which is too large where they share memory."""
    from .. import product_runs as runs
    commands = sealed.get("commands") if isinstance(sealed, dict) and isinstance(sealed.get("commands"), dict) else {}
    peaks = {}
    for name, entry in commands.items():
        reference = entry.get("reference") if isinstance(entry, dict) else None
        peak = reference.get(runs.MEMORY_PEAK) if isinstance(reference, dict) else None
        if type(peak) is int and peak > 0:
            peaks[name] = peak
    if not peaks:
        return None
    if memory is None:
        from ..pair import memory_gb
        memory = memory_gb()
    if not ex._finite(memory) or memory <= 0:
        return None
    command = max(sorted(peaks), key=peaks.get)
    planned, room = math.ceil(RENDER_MARGIN * peaks[command]), int(RENDERS_SHARE * memory * 1024)
    return {"fit": max(0, room // planned - SPARE_RENDERS), "holds": room // planned, "spare": SPARE_RENDERS,
            "command": command, "render_mb": peaks[command], "planned_mb": planned,
            "memory_mb": int(memory * 1024), "renders_mb": room}


def authors_at_once(ctx, width):
    """How many of a group's authors a product job runs at once, of the ``width`` its settings and its
    requests give (the least of max_agents and the requests): (that number, what memory said). No wider than
    the renders the memory holds less the spare one (authors_fit), and one at least: a job whose memory holds
    no author's render as it is planned still has to work, and the event of a group that it makes narrower
    for that says that one author works beyond the plan.
    The second is None where memory did not make the group narrower: where nothing is known of it (a job
    frozen without the measure runs as it always did), and for a group that is one author wide already,
    whatever the memory holds. So one author whose render does not fit as it is planned runs all the same
    and NOTHING is said of it: not for a group of one, nor for an author that is called alone (run_agent,
    which never asks here: a layer of one unit, every repair). Else authors_fit's answer with ``asked``:
    the width before."""
    from . import product as reference
    if not enabled(ctx.config):
        return width, None
    found = authors_fit(reference.contract(ctx.job_dir))
    if found is None or max(1, found["fit"]) >= width:
        return width, None
    return max(1, found["fit"]), {"asked": width, **found}


def narrowed_words(said):
    """What a group's event says where memory narrowed it (``said``: authors_at_once's), after the sentence
    that names the width: the numbers the width comes from, in MiB, so that whoever reads "2 at a time" can
    do the sum again (what the renders' share of the memory holds of the planned size, less the spare)."""
    holds, spare = said["holds"], said["spare"]
    if said["fit"]:
        rest = (", which holds " + str(holds) + " such renders, " + str(spare) + " of them kept spare for an author that runs a "
                "second one.")
    else:
        rest = (", which holds " + ("not one such render" if not holds else str(holds) + " such render" + ("" if holds == 1 else "s")
                                    + " and none beyond the " + str(spare) + " kept spare")
                + ": one author works at a time all the same.")
    return (" Memory narrowed it from " + str(said["asked"]) + ": one render of the product (" + said["command"] + ") held "
            + str(said["render_mb"]) + " MiB when the reference was made (its processes' own figures added up, which is too "
            "much where they share memory) and an author is planned as " + str(said["planned_mb"])
            + " MiB; " + str(said["renders_mb"]) + " MiB of the " + str(said["memory_mb"]) + " MiB this process may use are for "
            "the authors' renders" + rest)


def call_event(role, asked):
    """What the job's record says when an author call of a product job starts (``asked``: its
    request): what the session does, and to which unit. Every other job's call writes "its own
    implementation of the selected graph", which a product job's author never does."""
    units = [str(name) for name in asked.get("capabilities") or ()]
    what = ("the unit " + units[0] if len(units) == 1 else "the units " + ", ".join(units[:5]) if units
            else "the scope " + str(asked["scope"]) if asked.get("scope") else "the selected units")
    if role == "repair":
        if asked.get("passages"):
            what = "the group of repeated passages " + str(asked["passages"]) + " (files of " + what + ")"
        return ("An author session is correcting its change of " + what + ", with which the product differed from the "
                "original's.")
    if asked.get("passages"):
        return ("An author session is moving the passages that files of " + what + " repeat into one file they share ("
                + str(asked["passages"]) + "), without changing what the project renders.")
    return "An author session is making " + what + " smaller in place, without changing what the project renders."


def duplicates(authoring, files, kept=()):
    """The groups of files with the same bytes among the drafts in ``authoring`` of which at least one
    is of ``files`` (a unit's; None: any), each sorted, the groups in the order of their first
    path. A file the job keeps as the original's (``kept``) and an empty file are in no group."""
    try:
        drafts = stages.generated_files(authoring)
    except (OSError, ValueError):
        return []
    same = {}
    for name, digest in drafts.items():
        if name not in kept and (Path(authoring) / name).stat().st_size:
            same.setdefault(digest, []).append(name)
    return sorted(sorted(names) for names in same.values()
                  if len(names) > 1 and (files is None or files & set(names)))


def author_feedback(ctx, asked, *, authoring=None, base=None):
    """The feedback of one author call of a product job (authoring.request_feedback hands such a job's
    calls over): the request (``controller_request``: the role, the instructions, the unit's
    capabilities and scope), what the call is told of its unit and of the product (told), why the
    job's last attempt was refused where the call is one of the job's own workspace
    (``rejected_output``, as for every job), the candidate a workspace started from where that is
    not the current one (``started_from``), and for a repair what the job found different
    (``product_difference``, difference). Nothing of a check, a comparison of behavior or the
    controller's memory: a product job has none of them."""
    plan = ctx.read("plan.json")
    workspace = ctx.job_dir / "authoring" if authoring is None else Path(authoring)
    feedback = {"controller_request": asked, "product": told(ctx, plan, asked, workspace)}
    if base is not None and base != ledger.candidate(ctx.state):
        feedback["started_from"] = base
    refused = ctx.job_dir / "attempts" / str(ctx.checkpoint["attempt"]) / "rejection.json"
    if authoring is None and refused.is_file():
        feedback["rejected_output"] = {key: value for key, value in ex._read(refused).items() if key != "phase"}
    if asked.get("role") == "repair":
        found = difference(ctx, plan, asked, feedback["product"])
        if found:
            feedback["product_difference"] = found
    return feedback


MAX_RANGES, MAX_PLACES = 20, 20  # the ranges of differing frames and the places of a failed build one feedback lists


def difference_note(visual=False):
    """The note of what a repair is told of a comparison that did not hold
    (feedback.product_difference.note, author.product.feedback.difference). What a command that
    was not built or failed says is every product job's. Which commands are listed, what one
    that differs holds and what the repair does with it are the job's own: the entries named
    after the template's slots, and their ``.visual`` ones in a job that compares ``visual``ly.
    A sentence that both jobs read stands once, in the template."""
    return prompts.render(
        "author.product.feedback.difference",
        compared=prompts.text("author.product.feedback.difference.compared.visual" if visual
                              else "author.product.feedback.difference.compared"),
        correct=prompts.text("author.product.feedback.difference.correct.visual" if visual
                             else "author.product.feedback.difference.correct"))


def difference(ctx, plan, asked, product=None):
    """feedback.product_difference of a repair call: what the newest comparison of the product on the
    code the call starts from found (the observation compare_product saved: ledger.current), as
    counts and positions. Each command that is not identical: its id, tier and status; of a
    different one, per decoded stream how many units each side has, the first that differs, how
    many differ and their ranges, the names of the properties that differ, the segments that
    differ with their frames and whether the call's own commands feed them, and how far the
    pictures are apart where that was measured; of one that was not built, the places in the
    candidate's files that the build names; of one that failed, how it ended and the last lines
    the command itself printed on the candidate (failed). Never a value of the reference: no hash, no property's
    value, no word of the build's output. Of the hidden values of the product's space (the commands
    the job drew and names to nobody: product_space) a call is told ONE number, how many of them
    did not render the original's product (``hidden_differing``: product_space.differing, the rows
    that are different, not built or failed, together; one that was not compared is not counted). Never a row, a stream,
    a frame, a count of one or how each ended: a candidate that is given the value on its command
    line could spell it back through any of them. None where no comparison of this code is on
    record or it found nothing.

    ``product``: what the call is told of its unit (told's answer), where the caller made it
    already: its segments are the call's own, and told, which reads the original's commit for the
    lines that never ran, is not asked a second time.

    In a job that compares visually a different command also says what its pictures read
    (``outputs``: _pictures), and the note says that job's fields (difference_note)."""
    from .. import product_space
    _, observed = ledger.current(ctx.state, OBSERVATION)
    if not isinstance(observed, dict):
        return None
    rows = [row for row in observed.get("commands") or () if isinstance(row, dict)]
    hidden = product_space.differing(rows)  # which statuses count stands in one place (product_space.NOT_HELD)
    if product is None:
        product = told(ctx, plan, asked, ctx.job_dir / "authoring")
    own = {segment["id"] for segment in product.get("segments") or ()}
    frames = {segment.get("id"): segment.get("frames") for segment in _record(ctx, SEGMENTS, []) if isinstance(segment, dict)}
    tails = observed.get("tails") if isinstance(observed.get("tails"), dict) else {}
    ended = observed.get("ended") if isinstance(observed.get("ended"), dict) else {}
    commands, places = [], None
    for row in rows:
        if row.get("status") not in ("different", "not_built", "failed") or row.get("tier") == product_space.TIER:
            continue
        entry = {key: row[key] for key in ("id", "tier", "status") if key in row}
        found = row.get("difference") if isinstance(row.get("difference"), dict) else {}
        if row["status"] == "not_built":
            build = found.get("build") or {}
            entry["build"] = {"status": build.get("status"), "where": [
                {key: place[key] for key in ("file", "line") if key in place}
                for place in (build.get("where") or [])[:MAX_PLACES] if isinstance(place, dict)]}
        elif row["status"] == "different":
            entry["streams"] = [{
                **{key: stream.get(key) for key in ("output", "stream", "type", "units", "first")},
                "count": (stream["units"][0] - stream["equal"]) if isinstance(stream.get("units"), list)
                and isinstance(stream.get("equal"), int) else None,
                "differs": (stream.get("differs") or [])[:MAX_RANGES],
                **({"timing": stream["timing"][:MAX_RANGES]} if stream.get("timing") else {})}
                for stream in found.get("streams") or () if isinstance(stream, dict)
                and (stream.get("first") is not None or stream.get("timing"))]
            fields = sorted({name for item in found.get("structure") or () if isinstance(item, dict)
                             for name in (item.get("fields") or item.get("container") or {})})
            if fields:
                entry["fields"] = fields
            if found.get("segments"):
                entry["segments"] = [{"id": name, "frames": frames.get(name), "own": name in own}
                                     for name in found["segments"][:MAX_SEGMENTS]]
            magnitude = found.get("magnitude") or {}
            if magnitude:
                entry["largest"] = {key: magnitude[key] for key in ("largest_mean", "largest_step", "frames_differing")
                                    if key in magnitude}
            pictures = _pictures(found.get("visual"))
            if pictures:
                entry["outputs"] = pictures
        else:
            # A command that failed: how it ended and what it printed itself on the candidate (the row is a
            # declared command's: a hidden value's was left out above, and the observation keeps neither of one).
            places = _places(ctx) if places is None else places
            entry.update(failed(row, tails.get(row.get("id")), ended.get(row.get("id")), places))
        commands.append(entry)
    if not commands and not hidden:
        return None
    visual = visual_bounds(_record(ctx, CONTRACT, {})) is not None
    return {"note": difference_note(visual), "match": observed.get("match"),
            "candidate": observed.get("candidate"), "commands": commands, **({"hidden_differing": hidden} if hidden else {})}


_FIGURE = ("reading", "bound", "share")  # of a figure of an output's pictures, the numbers a feedback gives
_FACTS = ("pictures", "picture", "pix_fmt", "readable")  # what a candidate's pictures can be that the original's are not


def _pictures(verdicts):
    """Of a different row's verdicts in a job that compares visually ({output: what the comparison
    found of that output's pictures and of its film}), what a repair is told: for each output that
    was measured (MAX_OUTPUTS at most, in the order of their paths) its path, the largest share of a
    bound that a figure uses, the figure that is of, how many pictures were measured, and for each
    figure its largest reading, its bound, its share, the pictures where it reads most and the
    ranges of pictures above the bound (MAX_RANGES), a figure the command is not held to (the
    quick command's flicker: ``unheld``) left out, for its reading above a bound is no fault of
    the candidate's; the pictures of the original's render that
    the candidate's did not write (their paths in the candidate's own tree, MAX_NAMED at most,
    and how many there are: ``missed``);
    and whether the film is what the original's encoder step writes of the candidate's pictures,
    with the reason's code where it is not and the files of that step the candidate changed;
    and, for an output whose pictures are another number, size or pixel format than the
    original's or cannot be read, the two values of each (``facts``, by the names of _FACTS: no
    figure is read of such pictures). Readings, bounds, counts, those facts and paths of the
    candidate's own files: never a picture, a digest or a pixel of the reference. [] where the
    comparison says nothing of any output's pictures."""
    listed = []
    for path in sorted(verdicts) if isinstance(verdicts, dict) else ():
        verdict = verdicts[path]
        if not isinstance(verdict, dict) or "error" in verdict:
            continue
        entry = {"output": path, **{key: verdict[key] for key in ("share", "worst", "pictures") if key in verdict}}
        figures = verdict.get("figures") if isinstance(verdict.get("figures"), dict) else {}
        entry["figures"] = {
            name: {**{key: figure[key] for key in _FIGURE if key in figure},
                   "frames": list(figure.get("frames") or ())[:MAX_RANGES],
                   "outside": list(figure.get("outside") or ())[:MAX_RANGES]}
            for name, figure in figures.items() if isinstance(figure, dict) and not figure.get("unheld")}
        if verdict.get("missing"):
            entry["missing"] = [name for name in verdict["missing"] if isinstance(name, str)][:MAX_NAMED]
            if type(verdict.get("missed")) is int:
                entry["missed"] = verdict["missed"]
        # How many pictures, of which size and pixel format: [the original's, the candidate's] where the two differ.
        facts = verdict.get("facts") if isinstance(verdict.get("facts"), dict) else {}
        differ = {key: list(facts[key]) for key in _FACTS
                  if isinstance(facts.get(key), (list, tuple)) and len(facts[key]) == 2
                  and all(type(value) in (int, bool) or type(value) is str and len(value) <= 40 for value in facts[key])}
        if differ:
            entry["facts"] = differ
        film = verdict.get("film")
        if isinstance(film, dict):
            entry["film"] = {"held": film.get("held") is True, **({"why": film["why"]} if isinstance(film.get("why"), str) else {}),
                             **({"paths": [name for name in film["paths"] if isinstance(name, str)][:MAX_NAMED]}
                                if isinstance(film.get("paths"), list) else {})}
        listed.append(entry)
    return listed[:MAX_OUTPUTS]


def refusal(found, details=None):
    """The sentence of a refusal of drafts under the reasons ``found`` (judge's, with its
    ``details``), as integration words one (rewrite._rejection), for a save that integrates nothing
    (an implementation workspace's)."""
    from .. import rewrite
    return str(rewrite._rejection(found, details or {}))


LEVELS = ("narrow", "wide", "all")  # the ladder of the first candidate's files, from the least to every tracked file


def need_sets(ctx, plan, tracked):
    """The files of the first candidate at each level of the ladder (LEVELS), as sets of paths of the
    original's commit (``tracked``). narrow: what the traced renders read, started or checked for
    (the sealed product contract's ``need``); wide: also every tracked entry of a directory a
    render listed (its ``need_wide``), and every file a unit of the plan owns or the job keeps (the
    plan's units cover the wide set); all: every tracked file. A job whose freeze recorded no
    narrow set (nothing was traced) starts with what its units own. The license notices are in
    every set: no render reads one, and no edition of a project is delivered without them."""
    sealed = _record(ctx, CONTRACT, {})
    listed = lambda key: {name for name in sealed.get(key) or () if isinstance(name, str)} if isinstance(sealed.get(key), list) else None
    covered = owned_files(plan) | kept_files(plan)
    narrow, wide = listed("need"), listed("need_wide")
    narrow = covered if narrow is None else narrow
    wide = (covered if wide is None else wide) | covered | narrow
    beside = notices(tracked)
    return {"narrow": (narrow & tracked) | beside, "wide": (wide & tracked) | beside, "all": set(tracked)}


def started(state):
    """The level of the job's latest first candidate (the last start_from_original that made one), None
    before the first."""
    for op in reversed(state.history):
        if op.get("tool") == "start_from_original" and op.get("status") == "ok" and (op.get("result") or {}).get("candidate_id"):
            return (op.get("result") or {}).get("level") or "narrow"
    return None


@tool("start_from_original", "rewrite", "A product job's first candidate: lay the original's own files into the "
      "authoring workspace and save them as a candidate, without an author call. level says which files: narrow, "
      "the files the renders of the freeze were seen to need; wide, also every tracked entry of a directory a render "
      "listed and every file a unit of the plan owns; all, every tracked file of the original. The license notices "
      "are laid at every level. The first call makes the first candidate; a later call names a higher level, for a "
      "job whose first candidate does not render the product, and answers unchanged where that level holds the "
      "files the candidate has already. Every author call after it changes these files in place.",
      params={"level": {"type": "string", "enum": list(LEVELS), "default": "narrow",
                        "description": "Which of the original's files are laid: narrow (what the renders read), wide "
                                       "(also what a listed directory holds and what the units own), all (every "
                                       "tracked file)."}},
      requires=_sealed, effects="write_state", available=enabled)
def start_from_original(ctx, level="narrow"):
    from .. import rewrite
    from ..repository import write_commit_tree
    from .authoring import _drafts, number, save, saved, seal_frozen, unchanged_worktree
    config, job_dir, authoring = ctx.config, ctx.job_dir, ctx.job_dir / "authoring"
    if not enabled(config):
        raise Refused("Only a product job starts from the original's files")
    current, before = ledger.candidate(ctx.state), started(ctx.state)
    if current is not None and (before is None or LEVELS.index(level) <= LEVELS.index(before)):
        raise Refused("The job has its first candidate" + (", laid at the level " + before if before else "")
                      + ": start_from_original makes it once, and again only at a higher level (" + ", ".join(LEVELS) + ")")
    plan = ctx.read("plan.json")
    original = product_drafts.of_job(config, ctx.worktree)
    tracked, kept = original.names(), kept_files(plan)
    names = sorted(need_sets(ctx, plan, tracked)[level])
    if not names:
        raise Refused("The plan's units own no file of the original: there is nothing to start from")
    _drafts(authoring, "The job's authoring workspace")  # links could not be replaced
    unchanged_worktree(ctx, ctx.checkpoint)
    export = job_dir / DIRECTORY / ("start-" + uuid.uuid4().hex)
    export.parent.mkdir(mode=0o700, exist_ok=True)
    try:
        export.mkdir(mode=0o700)
        write_commit_tree(ctx.worktree, config["base_commit"], export, project_only=bool(config.get("project_subdir")))
        # What the original tracks in a directory nanolize never measures (vendor, a nested build, ...) is laid
        # like any other file: the author builds with it, the candidate holds it as long as the drafts do, and a
        # save refuses one that is changed or new there. Only what lies in a directory no job ever reads as
        # drafts (a cache, an environment, nanolize's own) is not laid.
        laid = [name for name in names if (export / name).is_file() and not (export / name).is_symlink()
                and rewrite._directory_kind(export, Path(name).parts[:-1]) not in ("private", "runtime")]
        if current is not None and set(laid) == set(saved(ctx, current)[0]["archive"]["files"]):
            # This level holds the files the candidate has: nothing is laid, and no candidate is made.
            return {"outcome": "unchanged", "level": level, "files": len(laid)}
        seal_frozen(ctx)  # as a restore does before it replaces the drafts
        stages.clear_drafts(authoring)
        for name in laid:
            (authoring / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(export / name, authoring / name, follow_symlinks=False)
    finally:
        shutil.rmtree(export, ignore_errors=True)
    held = stages.generated_files(authoring)
    progress = ex._progress(config)
    progress.pop("author_call", None)  # the drafts are no author call's
    again, attempt = current is not None, number(ctx)
    made = save(ctx, "original", "The original's files of the level " + level + ", laid out as the first candidate",
                progress, mode=START_EVENT, level=level)
    counts = {"level": level, "files": len(held), "kept_files": len(kept & set(held)),
              "left_out": len(tracked) - len(held), "in_unread_directories": len(names) - len(laid)}
    if made.get("outcome") != "done":
        # Refused: no candidate was made. The drafts go back to the candidate the job holds (none: no file), so
        # that the workspace is never other files than the job's candidate after a start.
        if current is None:
            stages.clear_drafts(authoring)
        else:
            record, archive = saved(ctx, current)
            put_back(authoring, archive, record["archive"]["files"], set(held) | set(record["archive"]["files"]))
        return {**made, **counts}
    # Said once the candidate exists: a start that was refused laid nothing the job keeps.
    ex._event(job_dir, START_EVENT, "The original's own files are laid into the workspace as the job's "
              + ("first candidate again, at the level " + level if again else "first candidate (the level " + level + ")")
              + f": {len(held)} files, {len(kept & set(held))} of them kept as the original's; "
              f"{len(tracked) - len(held)} tracked files of the original are not among them.",
              attempt=attempt, event_codes=[START_EVENT, "product_start_" + level])
    return {**made, **counts}


def observations(state, kind=OBSERVATION):
    """The job's observations of ``kind`` (the artifacts its operations that returned saved), newest
    first, each as (the operation's journal line, the artifact's content)."""
    for op in reversed(state.history):
        if op.get("status") != "ok":
            continue
        for reference in reversed(op.get("artifacts") or []):
            if reference["kind"] == kind:
                yield op, ledger._content(state.job_dir, reference)


def last_good(state, tier=None):
    """The id of the newest candidate whose product a comparison found identical to the original's (or
    within its tolerance, or within the bounds of a job that compares by the pictures), None while
    there is none. ``tier``: only a comparison of that tier counts
    ("full": the candidate a delivery may take). A comparison counts for the candidate it ran on."""
    for op, content in observations(state):
        if (content.get("outcome") in GOOD and op.get("candidate")
                and (tier is None or content.get("tier") == tier)):
            return op["candidate"]
    return None


def put_back(authoring, archive, held, names):
    """Bring the files ``names`` of the drafts in ``authoring`` to what the candidate with the archive
    ``archive`` holds (``held``: its files, {path: sha256}): a file it holds is copied over the
    draft, with its mode, and a file it does not hold is removed, with the directories that are
    left holding nothing."""
    root = Path(authoring)
    for name in sorted(names):
        target = root / name
        if target.is_symlink() or target.is_file():
            target.unlink()
        if name in held:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(Path(archive) / name, target, follow_symlinks=False)
            continue
        for parent in target.parents:
            if parent == root or not parent.is_dir() or any(parent.iterdir()):
                break
            parent.rmdir()


@tool("revert_product_changes", "rewrite", "Put files of the current candidate back to what an earlier candidate of a "
      "product job holds, and save the result as a new candidate, without an author call: files names the paths (unit "
      "then says whose they are), or unit alone a unit of the plan, whose own files are put back; candidate_id names "
      "the earlier candidate (the last one whose product was compared and found identical, when none is named). A file "
      "the earlier candidate does not hold is removed. files lists the paths that were put back; nothing is saved when "
      "none differs.",
      params={"reason": {"type": "string", "minLength": 1, "maxLength": 500}, "files": PATHS,
              "unit": {"type": ["string", "null"], "maxLength": 200,
                       "description": "A unit of the plan (a capability's id, or a scope's): without files, its own "
                                      "files are put back; with files, the unit they are a change of."},
              "candidate_id": {"type": ["string", "null"], "maxLength": 40,
                               "description": "The saved candidate whose files are put back; null: the last candidate "
                                              "whose product was found identical to the original's."}},
      required=("reason",), requires=_sealed, effects="write_state", available=enabled)
def revert_product_changes(ctx, reason, files=None, unit=None, candidate_id=None):
    from .authoring import _drafts, _reason, changed_since, keep_drafts, number, save, saved, seal_frozen, unchanged_worktree
    from .workspaces import _same
    reason, authoring = _reason(reason), ctx.job_dir / "authoring"
    if not enabled(ctx.config):
        raise Refused("Only a product job puts files back to an earlier candidate's")
    if files is None and unit is None:
        raise Refused("Name what is put back: files, or a unit")
    current = ledger.candidate(ctx.state)
    if current is None:
        raise Refused("The job has no candidate yet (start_from_original makes the first)")
    target = candidate_id or last_good(ctx.state)
    if target is None:
        raise Refused("No candidate of the job was compared and found to render the product: name candidate_id")
    (earlier, archive), (held, _) = saved(ctx, target), saved(ctx, current)
    changed, gone = changed_since(held, earlier)  # what the current candidate changed or added, and what it removed
    differing = set(changed) | set(gone)
    if files is None:
        wanted = product_drafts.unit_files(ctx.read("plan.json"), unit, [unit])
        if not wanted:
            raise Refused("unit names no unit of this job that owns files")
    else:
        wanted = set(files)
    names = sorted(differing & wanted)
    if not names:
        return {"outcome": "unchanged", "files": [], "reverted_to": target, **({"unit": unit} if unit else {})}
    _drafts(authoring, "The job's authoring workspace")  # links could not be replaced
    unchanged_worktree(ctx, ctx.checkpoint)
    keep_drafts(ctx, False)
    seal_frozen(ctx)  # as a restore does before it replaces the drafts
    progress = ex._progress(ctx.config)
    if not _same(authoring, held):  # the drafts are other files than the candidate's: the revert is of the candidate
        ledger.restore(ctx.job_dir, ctx.state.history, progress, current)
    put_back(authoring, archive, earlier["archive"]["files"], names)
    progress.pop("author_call", None)  # the drafts are no author call's
    ex._event(ctx.job_dir, "restoring", f"Putting {len(names)} " + ("file" if len(names) == 1 else "files") + " of the "
              "candidate back to what " + target + " holds, without invoking an author.", attempt=number(ctx),
              event_codes=[REVERT_MODE])
    made = save(ctx, "revert", reason, progress, mode=REVERT_MODE, reverted_to=target, reverted_from=current,
                files=len(names), **({"unit": unit} if unit else {}))
    return {**made, "files": names, "reverted_to": target, **({"unit": unit} if unit else {})}


def unspoken(ctx, left_out, files):
    """The ones of ``files`` of which a job that counted what ran says nothing because a delivered
    command gave no counts (``left_out``: the ids of those commands). The hint is of the renders
    that were counted together; what only a command without counts runs ran in none of them, and
    would be told as code that never ran. So nothing is said of a file the recorded render of
    such a command read or started, its build's steps among them (the graph the freeze kept of
    the command, product/reference/<id>/graph.json), and of no file at all where the job kept no
    graph of one of them: then nothing says what that command reads."""
    from . import product as reference
    read = set()
    for name in left_out:
        graph = _record(ctx, "/".join((reference.REFERENCE, str(name), GRAPH)), {})
        steps = graph.get("steps") if isinstance(graph, dict) else None
        if not isinstance(steps, list):
            return set(files)
        for part in (graph.get("launcher"), *steps):
            for key in ("reads", "started") if isinstance(part, dict) else ():
                read.update(path for path in part.get(key) or () if isinstance(path, str))
    return set(files) & read


@tool("collect_product_coverage", "rewrite", "In a product job, render the original once more by each command that is "
      "delivered (the tier full; where the product declares a space, by its probe too, a declared value of another "
      "size; never by a hidden value), with its compilers and its interpreter counting what ran, and keep which "
      "functions and which lines of the units' files ran in none of these renders: a hint for the authors, who are "
      "told of it for their own unit, and evidence of nothing. Only C, C++, Python and the scripts Node runs are "
      "counted; a job with no such file is not rendered (skipped). Each render has a time limit of its own, by what the reference's render of the "
      "command took, and never the job's whole time. A command whose build or render fails with the counting, runs "
      "out of that time (timed_out) or leaves counts that cannot be read is left out and named (left_out), and of the "
      "files its recorded render read nothing is told (what only that command runs was counted by no render); where "
      "none gave counts there are no hints (none). Neither fails the job: the outcome says which, and one event of "
      "the job's record says the same. skip names a reason the caller has to render nothing now (no_time: the "
      "time the job has left does not hold these renders beside the comparisons it still owes): nothing is "
      "rendered, the outcome is skipped with that reason, and the event says it.",
      params={"skip": {"type": ["string", "null"], "enum": [*SKIPS, None], "default": None,
                       "description": "Render nothing and say why there is no hint: no_time, the job's time does "
                                      "not hold the counting renders beside the comparisons it still owes."}},
      requires=_sealed, effects="execute_checks write_state", available=enabled)
def collect_product_coverage(ctx, skip=None):
    from .. import product_batches, product_contract, product_coverage
    from .. import product_runs as runs
    from . import freeze
    from . import product as reference
    config, job_dir = ctx.config, ctx.job_dir
    if not enabled(config):
        raise Refused("Only a product job counts what a render of its original ran")
    if skip is not None:
        if skip not in SKIPS:
            raise Refused("skip names no reason to count nothing: " + ", ".join(SKIPS))
        # The caller's own reason to render nothing (the order's clock, strategies.product._coverage): on record
        # like every other way the hint can be missing, and nothing of an earlier call is touched.
        ex._event(job_dir, "restoring", "No hint of what a render of the original leaves unrun: " + SKIPS[skip]
                  + ". The authors are told nothing of it, and nothing else of the job depends on it.",
                  event_codes=[COVERAGE_EVENT + "_none"])
        return {"outcome": "skipped", "reason": skip}
    plan, block = ctx.read("plan.json"), config[product_contract.FIELD]
    files = sorted(owned_files(plan) - kept_files(plan))
    counted = [name for name in files if name.endswith(product_coverage.COUNTED)]
    target = job_dir / DIRECTORY / COVERAGE
    if not counted:
        return {"outcome": "skipped", "reason": "no_counted_language"}  # nothing would be rendered for
    commands, beyond = measured(block)
    sealed = reference.contract(job_dir) or {}
    # The compilers the recorded renders called by a full path: a wrapper on the PATH is never met by such a call.
    # Those of the quick command's render, which every job keeps, and with them those of the render of the command
    # that is counted: the same where the build is shared, and more where that command starts a compiler itself.
    quick = product_coverage.compilers(_record(ctx, GRAPH, {}))

    def compilers(command):
        own = _record(ctx, "/".join((reference.REFERENCE, str(command["id"]), GRAPH)), {})
        return sorted({*quick, *product_coverage.compilers(own)})

    def one(command):
        """The original rendered by ``command`` with the counting, within that render's own time: (its
        counts, None, None), or (None, why it gave none, the same in words)."""
        name, limit = "coverage-" + command["id"], counting_seconds(block, sealed, command)
        if time.time() >= ex._deadline(config):
            return None, "timed_out", "the job's time ended before it was rendered"
        try:
            # One render an entry, and one sending a render: the batch reads the counts of one command's export,
            # and the time of one command is never another's.
            answer = runs.send(ctx.worktree, block, [{"name": name, "commit": config["base_commit"],
                                                      "commands": [command["id"]], "coverage": files,
                                                      "compilers": compilers(command)}],
                               min(ex._deadline(config), time.time() + limit), kind=sealed.get("node"),
                               hide=reference._private(config))
        except (OSError, ValueError, RuntimeError, LookupError) as error:
            if isinstance(error, ex.WORKER_STOPS):
                raise  # the worker's own stop, never a fault of this step
            return None, "render_unavailable", "the render could not be made (" + type(error).__name__ + ")"
        found = (answer.get("renders") or {}).get(name) or {}
        row = (found.get("commands") or {}).get(command["id"]) or {}
        hints = found.get("coverage")
        within = "its time for the counting (" + str(round(limit)) + " s, or what the job had left)"
        if answer.get("reason") or found.get("reason"):
            reason = str(answer.get("reason") or found.get("reason"))
            return None, reason, "nothing was rendered (" + reason + ")"
        if row.get("status") == "timed_out" or row.get("reason") == "budget_exhausted":
            return None, "timed_out", "the original did not build and render within " + within
        if row.get("status") != "rendered":
            return None, str(row.get("status") or "not_rendered"), (
                "the original did not build or render with its compilers counting (" + str(row.get("status") or "not rendered")
                + ")")
        if not isinstance(hints, dict) or not any((hints.get("languages") or {}).values()):
            if str(found.get("coverage_error") or "").startswith("TimeoutError"):
                return None, "timed_out", "the counts were not read within " + within
            return None, "no_counts", "the render left no counts that could be read"
        return hints, None, None

    answers, left_out, said = {}, {}, []
    with freeze._telling(ctx, "collect_product_coverage", stage="renders", renders=len(commands)):
        # One after another; or, where the owner lets render batches be outstanding together (render_batches), as
        # many of these renders at once, each within its own time from when it is sent: none reads another's.
        ahead = product_batches.each(commands, one)
        for index, command in enumerate(commands):
            hints, reason, words = ahead[index] if index < len(ahead) else one(command)
            if hints is None:
                left_out[command["id"]] = reason
                said.append(command["id"] + ": " + words)
            else:
                answers[command["id"]] = hints
    left_out.update({name: "not_measured" for name in beyond})
    if beyond:
        said.append(", ".join(beyond) + ": not measured (a job measures " + str(MAX_MEASURED) + " commands at most)")
    if not answers:
        # No hints: the reasons, in one event, and no file (one of an earlier call goes).
        target.unlink(missing_ok=True)
        ex._event(job_dir, "restoring", "No hint of what a render of the original leaves unrun: " + "; ".join(said)
                  + ". The authors are told nothing of it, and nothing else of the job depends on it.",
                  event_codes=[COVERAGE_EVENT + "_none"])
        return {"outcome": "none", "reason": next(iter(left_out.values())), "left_out": left_out}
    hints = product_coverage.union(answers.values())
    # What only a command without counts runs ran in no render that was counted, and would read as code that
    # never ran: of the files such a command's recorded render read, nothing is said (unspoken).
    quiet = unspoken(ctx, left_out, counted)
    # ``command``: the first of the commands that gave counts, for a reader that knows one render.
    kept = {"command": next(iter(answers)), "commands": list(answers),
            "unrun": {name: found for name, found in hints["unrun"].items() if name not in quiet},
            "lines": {name: found for name, found in hints["lines"].items() if name not in quiet},
            "languages": hints["languages"], "nothing_for": sorted(set(hints["nothing_for"]) | quiet),
            **({"left_out": left_out} if left_out else {})}
    target.parent.mkdir(mode=0o700, exist_ok=True)
    ex._save(target, kept)
    functions = sum(len(names) for names in kept["unrun"].values())
    never = {name: len(product_coverage.ranges(found)) for name, found in kept["lines"].items()}
    never = {name: number for name, number in never.items() if number}
    ranges = sum(never.values())

    def count(number, single, several):
        return str(number) + " " + (single if number == 1 else several)
    ex._event(job_dir, "restoring", "Counted what ran in " + count(len(answers), "more render", "more renders")
              + " of the original, by what is delivered (" + ", ".join(answers) + "): "
              + count(functions, "function", "functions") + " of " + count(len(kept["unrun"]), "file", "files") + " and "
              + count(ranges, "range", "ranges") + " of lines of " + count(len(never), "file", "files") + " ran in none; of "
              + count(len(kept["nothing_for"]), "file", "files") + " nothing can be said."
              + (" No counts of " + "; ".join(said) + "." if said else "")
              + " The authors are told of it for their own unit, as a hint."
              + (" Of " + count(len(quiet), "file", "files") + " among those nothing is said because a command without "
                 "counts read " + ("it" if len(quiet) == 1 else "them") + " in its recorded render: what only that command "
                 "runs was not counted." if quiet else ""), event_codes=[COVERAGE_EVENT])
    return {"outcome": "done", "command": kept["command"], "commands": kept["commands"], "unrun": functions, "ranges": ranges,
            "files": len(kept["unrun"]), "unknown": len(kept["nothing_for"]), **({"left_out": left_out} if left_out else {})}


@tool("merge_identical_files", "rewrite", "In a product job, replace each file of the current candidate that is a copy of "
      "another, byte for byte, by one line that includes the other, and save the result as a new candidate, without an "
      "author call. Only files the C preprocessor reads are merged, where the recorded render read the copy in build "
      "steps alone and what the copy itself includes is found from the kept file's place too. files lists the copies "
      "that were replaced, kept the files they now include, includes which file each replaced copy includes since "
      "(what the job counted of a copy when it rendered the original counts for that file too: an author is told that "
      "code of the file never ran only where it ran through none of its copies either), ties the units that need "
      "another unit since (the unit of a "
      "replaced copy is worked on after the unit of the file it includes); a copy whose merge would make units need "
      "each other in a ring stays as it is; nothing is saved where there is none. That the product "
      "stays the same is not shown by this step: the candidate is compared like any other, and "
      "revert_product_changes puts a copy back.",
      params={"reason": {"type": "string", "minLength": 1, "maxLength": 500}}, required=("reason",), requires=_sealed,
      effects="write_state", available=enabled)
def merge_identical_files(ctx, reason):
    from .. import product_manifest
    from .authoring import _drafts, _reason, keep_drafts, number, reseal, save, saved, seal_frozen, unchanged_worktree
    from .workspaces import _same
    reason, authoring = _reason(reason), ctx.job_dir / "authoring"
    if not enabled(ctx.config):
        raise Refused("Only a product job merges the copies among its files")
    current = ledger.candidate(ctx.state)
    if current is None:
        raise Refused("The job has no candidate yet (start_from_original makes the first)")
    plan = ctx.read("plan.json")
    held, archive = saved(ctx, current)
    # The files units own, as the candidate holds them: what a merge may touch. Read in the candidate's archive
    # first, so that a job with no copy to merge is left exactly as it was.
    files = sorted((owned_files(plan) - kept_files(plan)) & set(held["archive"]["files"]))
    found = product_manifest.merges(archive, _record(ctx, GRAPH, {}), files)
    # What the merges mean for the units (product_manifest.tied): the unit of a replaced copy needs the unit of
    # the file it then includes. A merge that would make units need each other in a ring, or of a file no unit
    # owns, is not made: only the merges that answer are.
    units = owning_units(plan)
    _, found = product_manifest.tied(units, found)
    if not found:
        return {"outcome": "unchanged", "files": [], "kept": []}
    _drafts(authoring, "The job's authoring workspace")  # links could not be replaced
    unchanged_worktree(ctx, ctx.checkpoint)
    keep_drafts(ctx, False)
    seal_frozen(ctx)  # as a restore does before it replaces the drafts
    progress = ex._progress(ctx.config)
    if not _same(authoring, held):  # the drafts are other files than the candidate's: the merge is of the candidate
        ledger.restore(ctx.job_dir, ctx.state.history, progress, current)
    changed = product_manifest.merged(authoring, found)
    if not changed:
        reseal(ctx, progress)  # (a restore is counted in the progress)
        return {"outcome": "unchanged", "files": [], "kept": []}
    progress.pop("author_call", None)  # the drafts are no author call's
    ex._event(ctx.job_dir, "restoring", f"Replacing {len(changed)} " + ("file that is a copy" if len(changed) == 1 else
              "files that are copies") + " of another by one line that includes the other, without invoking an author.",
              attempt=number(ctx), event_codes=[COPIES_MODE])
    # The edges the copies that were replaced add between units, for the order's layers (the candidate's record
    # holds them too: a journal line that was lost is found by it).
    owner = {name: unit["id"] for unit in units for name in unit["files"]}
    ties = [{"file": item["replace"], "unit": owner[item["replace"]], "needs": owner[item["keep"]]}
            for item in found if item["replace"] in changed and owner[item["replace"]] != owner[item["keep"]]]
    # Which file each copy includes since, for what an author is told of the code that never ran (merged_copies:
    # the counts of a copy are the kept file's too). The candidate's record holds it for the same reason.
    includes = {item["replace"]: item["keep"] for item in found if item["replace"] in changed}
    made = save(ctx, "copies", reason, progress, mode=COPIES_MODE, files=len(changed), ties=ties, includes=includes)
    return {**made, "files": changed, "kept": sorted({item["keep"] for item in found if item["replace"] in changed}),
            "ties": ties, "includes": includes}
