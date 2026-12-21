# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The repeated passages of a product job: what files of several units hold line for line, moved into one file.

A product job's units are cut by program, and an author changes the files of its own unit alone. A
film of several scene programs holds passages that were copied from one program into the next, and
no unit's author can make one passage of them: it may not write the other copies. So the order
takes a layer of its own before the units' authors (strategies.product), in three kinds of steps:

1. find_repeated_passages, without a model: the passages of six lines or more that files of two or
   more units hold alike (product_passages.find), and the files that share them joined into groups
   that share no file (product_passages.groups). Each group names one of its units as its host and
   the path of one new file.
2. One author call a group (run_agent and run_parallel_agents with ``passages``, the group's id).
   What it hands in is held to rules of this layer alone (product_steps.rules): it may change the
   group's files and add the one new file, and nothing else (product_drafts.OUTSIDE_PASSAGES); the
   new file counts for the host unit; and the information that is measured is the group's (its
   files with the new one, against what the same files hold in the original), where every other
   call's is its unit's. The order compares what the groups' authors left and puts back a group
   whose change alters the product, as it does with a unit.
3. settle_repeated_passages, without a model: the end of the layer. From here on every save is
   measured by unit again, and a unit of a group that stayed may hold what it holds now where that
   is more than the original's: the host holds the shared file, which no unit held before.

What the layer is, every later step reads from the job's journal (layer): the groups, by the find
that finished, and whether a settle followed it. Nothing of it is in the plan or in the sealed
contract: the units stay what the freeze made them, the shared file is one more file of an existing
unit, and the group's other units are worked on after that unit (the settle's ``ties``, which the
order hands to its layers as it hands the ties of the merged copies).
"""
from __future__ import annotations

from .. import execution as ex
from .. import product_drafts, product_passages, prompts
from ..product_contract import enabled  # whether a job is a product job: these tools are available to no other
from . import Refused, ledger, tool
from . import product_steps as steps

FIND, SETTLE = "find_repeated_passages", "settle_repeated_passages"
RECORD = "passages.json"  # in the job's product directory: what the find found, each group with its passages, and the settle
FOUND_EVENT, SETTLED_EVENT = "product_passages", "product_passages_settled"  # the codes of the two steps' events
LEAN = ("id", "host", "units", "files", "file", "repeated", "saves")  # of a group, what the journal's line keeps
REASON = {"type": "string", "minLength": 1, "maxLength": 500}


def layer(state):
    """The job's layer of repeated passages as its journal has it, or None where the job found no
    group on the first candidate it has now: ``{"candidate": the candidate the groups were found
    on, "groups": {id: group}, "information": what the groups' files and the rest of their units'
    files hold in the original ({name: size}), "settled": the settle's result, or None while the
    layer is open}``. A first candidate that is laid again (a higher level) ends what was found on
    the one before it."""
    found = None
    for op in state.history:
        if op.get("status") != "ok" or op.get("kind", "op") != "op":
            continue
        result = op.get("result") or {}
        if op.get("tool") == "start_from_original" and result.get("candidate_id"):
            found = None
        elif op.get("tool") == FIND and result.get("groups"):
            found = {"candidate": result.get("candidate"), "groups": {group["id"]: group for group in result["groups"]},
                     "information": result.get("information") or {}, "settled": None}
        elif op.get("tool") == SETTLE and found is not None and result.get("outcome") == "done":
            found["settled"] = result
    return found


def sources(state):
    """{the new file of a group: the group's files} of the job's layer of repeated passages, open or
    settled ({} without one): the files whose passages a shared file holds, by which a save tells
    literal data that was moved into it from data that was stored in it (product_drafts.problems)."""
    found = layer(state)
    return {item["file"]: list(item["files"]) for item in found["groups"].values()} if found else {}


def used(state, ids):
    """{the new file of a group: the group's units} for the groups of the job's layer of repeated
    passages that hold a unit of ``ids``: the shared files that files of those units may use."""
    found = layer(state)
    return {item["file"]: list(item["units"]) for item in found["groups"].values()
            if set(item["units"]) & set(ids)} if found else {}


def group(state, name):
    """The group ``name`` of the job's open layer of repeated passages, or None: one the job found
    and has not settled (an author call is for such a group alone)."""
    found = layer(state)
    return None if found is None or found["settled"] is not None or not name else found["groups"].get(name)


def call_capabilities(ctx, passages, capabilities):
    """The capabilities of an author call for the group ``passages``: the group's units, its host
    first. Refused, before anything changes or is spent, in a job that is no product job, for an id
    that names no open group of the job, and beside ``capabilities`` that are not the group's units."""
    if not enabled(ctx.config):
        raise Refused("Only a product job has groups of repeated passages")
    found = group(ctx.state, passages)
    if found is None:
        raise Refused("passages names no group of repeated passages that this job found and has not settled ("
                      + FIND + " lists them)")
    if capabilities and set(capabilities) != set(found["units"]):
        raise Refused("capabilities differ from the units of " + str(passages) + ": name the group alone, or its units")
    return list(found["units"])


def measure(state, units, figures, added):
    """What the measure of information reads at a save, with the job's layer of repeated passages:
    ``(units, before, added)`` as product_drafts.unit_information and grown take them. ``units``:
    {unit: its paths} of the plan; ``figures``: what each holds in the original, and all files
    together (product_steps.before); ``added``: {path: unit} of the files calls added.

    A job without the layer is measured as it always was. While the layer is open, the files of a
    group are measured together, with the group's new file, under the group's id, and a unit that
    owns a file of a group is measured by its other files alone: a group's call moves code between
    units, so no unit of it holds what it held, and the group does. What they may hold is what the
    same files hold in the original (the find's ``information``). Once the layer is settled every
    unit is measured whole again; a unit of a group that stayed may hold what the settle found it
    to hold where that is more than the original's (the settle's ``base``), never less: the
    candidates from before the layer, which a revert may bring back, hold the original's."""
    found = layer(state)
    if found is None:
        return units, figures, added
    if found["settled"] is not None:
        base = found["settled"].get("base") or {}
        return units, {**figures, **{unit: max(size, figures.get(unit, 0)) for unit, size in base.items() if unit in units}}, added
    groups = list(found["groups"].values())
    shared = {name for item in groups for name in (*item["files"], item["file"])}
    sets = {unit: sorted(set(paths) - shared) for unit, paths in units.items()}
    sets.update({item["id"]: sorted({*item["files"], item["file"]}) for item in groups})
    return (sets, {**figures, **found["information"]},
            {name: unit for name, unit in (added or {}).items() if name not in shared})


def _sets(units, groups):
    """What an open layer measures apart: {a group's id: its files} and {a unit that owns a file of
    a group: its other files}."""
    shared = {name for item in groups for name in item["files"]}
    return {**{unit: sorted(set(paths) - shared) for unit, paths in units.items() if set(paths) & shared},
            **{item["id"]: sorted(item["files"]) for item in groups}}


def _copies_ties(state):
    """The (unit, the unit it needs) pairs the job's merges of identical files named, kept or not:
    more edges than the units have can only keep a unit from hosting a group, never make a ring."""
    return [(tie["unit"], tie["needs"]) for op in state.history if op.get("tool") == "merge_identical_files"
            and op.get("status") == "ok" for tie in (op.get("result") or {}).get("ties") or ()]


def _tokens(archive, names):
    """The tokens of the files ``names`` of a candidate's archive that are text, counted as the job's
    size measurement counts a file; None where the tokenizer cannot be had."""
    from pathlib import Path
    try:
        from .. import code_size
        encoder = code_size._tokenizer()
    except Exception:  # noqa: BLE001  (a count for the report: its lack never fails the step)
        return None
    total = 0
    for name in sorted(names):
        path = Path(archive) / name
        if not path.is_file() or path.is_symlink():
            continue
        try:
            text = path.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            continue
        total += len(encoder.encode_ordinary(text)) if "\0" not in text else 0
    return total


def told(ctx, found):
    """feedback.product.passages of an author call for the group ``found``: the note that says what
    the call is for, the group's id, its host unit, the one new file and the passages the job found
    (each: a file, its first and last line as the candidate the groups were found on holds them,
    and the other files of the group that hold lines of it), read from what the find left."""
    record = steps._record(ctx, RECORD, {})
    full = next((item for item in record.get("groups") or () if isinstance(item, dict) and item.get("id") == found["id"]), {})
    return {"note": prompts.text("author.product.feedback.passages"), "id": found["id"], "unit": found["host"],
            "file": found["file"], "passages": list(full.get("passages") or ()),
            **({"passages_more": full["passages_more"]} if full.get("passages_more") else {})}


@tool(FIND, "rewrite", "In a product job, find the passages of six lines or more that files of two or more units of the "
      "current candidate hold alike (white space and comments aside; in a Python, YAML or make file the indentation counts), without an author call, and join "
      "the files that share them "
      "into groups that share no file. groups lists each group: its id, its files, its units with the host first (the "
      "unit the group's one new file will count for, which needs no other unit of the group), file (the path of that "
      "new file), repeated (the characters of its passages) and saves (what one copy of each would save at most). An "
      "author call with passages set to a group's id then moves the group's repetition into the new file; "
      "settle_repeated_passages ends the layer. characters, repeated and saves are of all files the units own; "
      "left_out names what was found and is in no group. No candidate is made, and outcome none says that the units "
      "repeat nothing.",
      params={"reason": REASON}, required=("reason",), requires=steps._sealed, effects="write_state", available=enabled)
def find_repeated_passages(ctx, reason):
    from .authoring import _reason, number, saved
    reason = _reason(reason)
    if not enabled(ctx.config):
        raise Refused("Only a product job looks for the passages its units repeat")
    current = ledger.candidate(ctx.state)
    if current is None:
        raise Refused("The job has no candidate yet (start_from_original makes the first)")
    if layer(ctx.state) is not None:
        raise Refused("The job found the passages its units repeat already: it looks for them once a first candidate")
    plan = ctx.read("plan.json")
    record, archive = saved(ctx, current)
    kept, held = steps.kept_files(plan), set(record["archive"]["files"])
    units = {name: sorted((set(paths) & held) - kept) for name, paths in steps.unit_paths(plan).items()}
    units = {name: paths for name, paths in units.items() if paths}
    depends = {unit["id"]: list(unit["depends_on"]) for unit in steps.owning_units(plan)}
    for unit, needs in _copies_ties(ctx.state):
        if needs not in depends.setdefault(unit, []):
            depends[unit].append(needs)
    # No new file at a path the candidate or the original's commit holds: one of the original's is not the job's to name.
    taken = held | product_drafts.of_job(ctx.config, ctx.worktree).names()
    found = product_passages.groups(product_passages.find(archive, units, kept), depends, taken=taken)
    groups = [item for item in found["groups"] if item["id"] not in units]  # (an id that is a unit's would be measured as it)
    figures = {key: found[key] for key in ("files", "characters", "repeated", "saves")}
    if not groups:
        return {"outcome": "none", "candidate": current, **figures, "left_out": len(found["left_out"])}
    # What the groups' files, and the rest of their units' files, hold in the original: read in the first candidate
    # and in this one, the larger of the two (a copy that was merged into one line holds less than it did, and a
    # revert may bring the original's copy back).
    sets, sizes = _sets(units, groups), []
    for name in dict.fromkeys((steps.first_candidate(ctx.state), current)):
        place = archive if name == current else saved(ctx, name)[1]
        sizes.append(product_drafts.unit_information(place, steps.candidate_files(place), sets, kept=sorted(kept)))
    information = {name: max(size[name] for size in sizes) for name in sets}
    target = ctx.job_dir / steps.DIRECTORY / RECORD
    target.parent.mkdir(mode=0o700, exist_ok=True)
    ex._save(target, {"candidate": current, "reason": reason, **figures, "groups": groups, "left_out": found["left_out"]})
    ex._event(ctx.job_dir, "restoring", f"Found the passages that files of several units repeat: {figures['repeated']:,} of "
              f"{figures['characters']:,} characters of the units' files stand in such passages, and one copy of each would "
              f"save {figures['saves']:,} at most. {len(groups)} " + ("group" if len(groups) == 1 else "groups")
              + " of files that share them, each for one author call.", attempt=number(ctx), event_codes=[FOUND_EVENT])
    return {"outcome": "done", "candidate": current, **figures,
            "groups": [{key: item[key] for key in LEAN} for item in groups], "information": information,
            "left_out": len(found["left_out"])}


@tool(SETTLE, "rewrite", "In a product job, end the layer of repeated passages, without an author call: every save after it "
      "is measured by unit again. kept lists the groups whose files the current candidate holds changed, unchanged those "
      "it holds as they were found (their author changed nothing, or their change was put back); base says what each "
      "unit of a kept group holds now, which it may hold from here on where that is more than the original's (the host "
      "holds the shared file); ties names, for each kept group, its other units as needing the host (they are worked "
      "on after it); tokens counts the groups' files with their new files before and after, group_tokens each "
      "group's. No candidate is made.",
      params={"reason": REASON}, required=("reason",), requires=steps._sealed, effects="write_state", available=enabled)
def settle_repeated_passages(ctx, reason):
    from .authoring import _reason, changed_since, number, saved
    reason = _reason(reason)
    if not enabled(ctx.config):
        raise Refused("Only a product job has a layer of repeated passages")
    found = layer(ctx.state)
    if found is None:
        raise Refused("The job found no group of repeated passages (" + FIND + " finds them)")
    if found["settled"] is not None:
        raise Refused("The job's layer of repeated passages is settled already")
    current, plan = ledger.candidate(ctx.state), ctx.read("plan.json")
    (record, archive), (start, before) = saved(ctx, current), saved(ctx, found["candidate"])
    changed, gone = changed_since(record, start)
    differing, groups = {*changed, *gone}, list(found["groups"].values())
    kept = [item for item in groups if differing & {*item["files"], item["file"]}]
    units = steps.unit_paths(plan)
    wanted = {unit: sorted(units[unit]) for item in kept for unit in item["units"] if unit in units}
    sizes = product_drafts.unit_information(archive, steps.candidate_files(archive), wanted,
                                            (record.get("made") or {}).get(steps.ADDED) or {},
                                            kept=sorted(steps.kept_files(plan)))
    base = {unit: sizes[unit] for unit in sorted(wanted)}
    ties = [{"group": item["id"], "unit": unit, "needs": item["host"]}
            for item in kept for unit in item["units"] if unit != item["host"]]
    # The tokens of each group's files with its new file, as the candidate the groups were found on holds them and
    # as this one does (a group that did not stay counts what it counted).
    counts = {item["id"]: {"before": _tokens(before, [*item["files"], item["file"]]),
                           "after": _tokens(archive, [*item["files"], item["file"]])} for item in groups}
    counted = all(None not in count.values() for count in counts.values())
    tokens = {key: sum(count[key] for count in counts.values()) for key in ("before", "after")} if counted else None
    settled = {"candidate": current, "kept": [item["id"] for item in kept],
               "unchanged": [item["id"] for item in groups if item not in kept], "base": base, "ties": ties,
               **({"tokens": tokens, "group_tokens": counts} if counted else {})}
    target = ctx.job_dir / steps.DIRECTORY / RECORD
    ex._save(target, {**steps._record(ctx, RECORD, {}), "settled": {**settled, "reason": reason}})
    ex._event(ctx.job_dir, "restoring", f"The repeated passages are settled: {len(kept)} of {len(groups)} "
              + ("group keeps" if len(kept) == 1 else "groups keep") + " the change of their author, and the others hold "
              "their files as they were found"
              + (f"; the groups' files count {tokens['after']:,} tokens, where they counted {tokens['before']:,}"
                 if tokens else "") + ".", attempt=number(ctx), event_codes=[SETTLED_EVENT])
    return {"outcome": "done", **settled}
