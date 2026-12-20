# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The order of a product job (strategies.product), step by step, with scripted authors and renders.

The strategy only chooses the next tool from the job's journal. So it is driven here against a
small model of a job (Job): each step it chooses is carried out on files in memory by what the
real tool would do to them (the first candidate, an author's change, a merge of a layer, a revert,
a comparison whose verdict the test scripts by the files a candidate holds, the delivery) and
written to the journal as the tool writes it; then the strategy is asked again, from nothing but
that journal. No model, no render, no repository: what is tested is the order.

- a harmless reduction is kept and delivered;
- a change that alters the product is found to be its unit's and put back, while the other units of
  its layer keep their reductions; a repair that helps is kept; two units wrong in one layer;
- a difference only the delivered size shows;
- the passages that files of several units repeat: each group of them one author call before the
  units', compared, repaired or put back like a unit, and the layer settled whatever stayed;
- the reduced original that does not render the product, the owner's limits, a comparison that gives
  no verdict, a step that is refused;
- any state has one next step: a new session finds the step the old one would have taken.

And once on a real job (SampleFilm): the sample film's job is taken through the order with the job's
own tools (its freeze, its renders and comparisons, the merge of a layer, the reverts) and an author
that is a script. Skipped where the sample cannot be rendered.
"""
import json
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch

import product_film
import product_sample as sample
from nanolize import execution, job_runner, job_tools, product_passages, strategies
from nanolize.job_tools import begin_session, freeze, ledger, product_shared, read_state
from nanolize.strategies import product

FREEZE = product_film.FREEZE

ORDER = ("create_workspace", "capture_product_reference", "seal_contract")
START = ("start_from_original", "compare_product:probe", "compare_product:full")  # the first candidate, held to every command
ORIGINAL = {"render.sh": "driver", "a.c": "scene a", "b.c": "scene b", "c.c": "scene c", "docs.md": "unused"}
UNITS = {"unit-driver": ["render.sh"], "unit-a": ["a.c"], "unit-b": ["b.c"], "unit-c": ["c.c"]}
LAYERS = [["unit-driver"], ["unit-a", "unit-b", "unit-c"]]


def smaller(files, unit):
    """An author that makes its unit smaller without changing the product."""
    return {**files, **{name: files[name] + " smaller" for name in UNITS[unit]}}


def wrong(files, unit):
    """An author whose reduction alters the product (at every size)."""
    return {**files, **{name: files[name] + " WRONG" for name in UNITS[unit]}}


def large_only(files, unit):
    """An author whose reduction alters only what the delivered size shows."""
    return {**files, **{name: files[name] + " LARGE" for name in UNITS[unit]}}


def fixed(files, unit):
    """A repair that takes the fault out and keeps the reduction."""
    return {name: text.replace(" WRONG", " smaller") for name, text in files.items()}


def nothing(files, unit):
    return dict(files)


# A group of repeated passages as the find names it: two scenes repeat lines, and the group's one new file counts
# for the first of them.
SHARED = {"id": "passages-1", "host": "unit-a", "units": ["unit-a", "unit-b"], "files": ["a.c", "b.c"], "file": "shared_1.inc"}
OTHER = {"id": "passages-2", "host": "unit-c", "units": ["unit-c", "unit-driver"], "files": ["c.c", "render.sh"], "file": "shared_2.inc"}
GROUPS = {group["id"]: group for group in (SHARED, OTHER)}


def shares(files, group):
    """A group's author that moves what the group's files repeat into its new file, without changing the product."""
    found = GROUPS[group]
    return {**files, **{name: files[name] + " shared" for name in found["files"]}, found["file"]: "what they repeat"}


def shares_wrong(files, group):
    """A group's author whose shared file alters the product."""
    found = GROUPS[group]
    return {**files, **{name: files[name] + " shared" for name in found["files"]}, found["file"]: "what they repeat WRONG"}


def removes(files, unit):
    """An author that removes its unit's file and adds one in its place."""
    left = {name: text for name, text in files.items() if name not in UNITS[unit]}
    return {**left, unit + ".new": "merged"}


class Job:
    """A product job in memory: its candidates' files, its journal and what each tool does to them."""

    def __init__(self, authors=None, repairs=None, layers=LAYERS, need=("render.sh", "a.c", "b.c", "c.c"),
                 reads_everything=False, calls=None, no_verdict=0, refuse=(), reference="captured", probe=True,
                 full_reads=(), wide=None, machine=(), outcomes=("identical", "different"), left=None, strict=False,
                 space=False, coverage="skipped", copies=None, ties=(), tied_layers=None, groups=()):
        self.authors, self.repairs = dict(authors or {}), {unit: list(found) for unit, found in (repairs or {}).items()}
        # What the next comparisons answer before the scripted verdicts (the machine's answers), what a comparison
        # calls a product that is rendered and one that is not, the seconds the job has left (None: no clock), where
        # the job runs (evidence is of a place), and whether the delivery reads the quick command too.
        self.machine, self.outcomes, self.left, self.place, self.strict = list(machine), outcomes, left, "node-a", strict
        self.seconds = {"probe": 10, "full": 100}
        self.space = space  # whether the product declares a space of values: its full comparisons hold hidden values
        self.coverage = coverage  # what the render that counts what the original runs answers
        self.copies = dict(copies or {})  # the files that are copies of another, each with the one line it becomes
        # What the merge says of the units ({"file", "unit", "needs"}), the layers the units are in with such edges
        # (``layers`` where None), and the edges the order last asked the layers with.
        self.ties, self.tied_layers, self.tied = list(ties), tied_layers, None
        # The groups of repeated passages the find names (none: the units repeat nothing), and the candidate it
        # named them on.
        self.groups = [dict(group) for group in groups]
        self.layers, self.need, self.reads_everything = layers, need, reads_everything
        self.calls, self.no_verdict, self.refuse, self.reference = calls, no_verdict, set(refuse), reference
        # Whether the product declares a quick command, and the files only the delivered commands read.
        self.probe, self.full_reads = probe, tuple(full_reads)
        self.wide = tuple(wide if wide is not None else need)  # the files of the level wide (the narrow ones unless named)
        self.candidates, self.current, self.drafts, self.checkpoint = {}, None, None, None
        self.how = {}  # how each candidate was made, as its record says (made)
        self.history, self.session, self.sessions, self.delivered, self.made = [], [], 1, None, 0

    # ---- the journal

    def state(self):
        progress = {"run": {"candidate": self.current, "delivered": self.delivered is not None}}
        commands = [*([{"id": "film-small", "tier": "probe"}] if self.probe else []), {"id": "film", "tier": "full"}]
        return job_tools.JobState({"job_dir": "/nonexistent", "strategy": {"name": "product"},
                                   "product": {"kind": "video", "commands": commands,
                                               **({"space": {"argument": "--seed", "values": [1, 99]}} if self.space else {})}},
                                  self.checkpoint, progress, tuple(self.session), tuple(self.history), self.sessions)

    def record(self, step, result, status="ok", seconds=0):
        line = {"kind": "op", "seq": len(self.history) + 1, "session": self.sessions, "tool": step.tool,
                "params": dict(step.params), "status": status, "outcome": result.get("outcome"), "result": result,
                "candidate": self.at, "caller": step.caller, "place": self.place, "duration_seconds": seconds}
        self.history.append(line)
        self.session.append(line)

    def resume(self, place=None):
        """A new session: the strategy has the whole journal and none of this session's operations.
        ``place``: the session runs elsewhere (another interpreter, another place for its renders)."""
        self.sessions, self.session, self.place = self.sessions + 1, [], place or self.place

    def by_hand(self, tool, **params):
        """A step that another caller takes (an owner by hand)."""
        self.run(strategies.Step(tool, params, caller="owner"))

    def lose_line(self):
        """A worker that died between the checkpoint of its last step and that step's journal line: what
        the step made is sealed, the line is not written. Returns the line."""
        self.session.pop()
        return self.history.pop()

    def evidence(self, tier):
        """What the delivery reads of ``tier``: the newest comparison of the files the job holds that was
        made where the job runs now, as its result; None without one."""
        now = self.candidates.get(self.current)
        found = [line["result"] for line in self.history if line["tool"] == "compare_product" and line["status"] == "ok"
                 and line["params"].get("tier") == tier and line["place"] == self.place
                 and line["params"].get("hidden") is not False  # one without the hidden values is no evidence of them
                 and self.candidates.get(line["candidate"]) == now]
        return found[-1] if found else None

    # ---- the files

    def save(self, files, **made):
        self.made += 1
        name = "candidate-" + str(self.made)
        self.candidates[name], self.how[name] = dict(files), made
        return name

    def orphans(self, state):
        """The candidates no line of the journal names as a step's result (a line that was lost)."""
        named = {line["result"].get("candidate_id") for line in self.history} | {
            entry.get("candidate_id") for line in self.history for entry in line["result"].get("requests") or ()}
        return [(name, self.how[name]) for name in self.candidates if name not in named]

    def renders(self, files, tier, hidden=True):
        """Whether these files render the original's product at ``tier`` (a full comparison ``hidden``:
        with the hidden values of the product's space, where it declares one)."""
        if self.reads_everything and "docs.md" not in files:
            return False
        if tier == "full" and any(name not in files for name in self.full_reads):
            return False
        return not any(" WRONG" in text or (tier == "full" and " LARGE" in text)
                       or (tier == "full" and hidden and self.space and " OTHER VALUES" in text) for text in files.values())

    def changes(self, state, candidate, base):
        ours, theirs = self.candidates[candidate], self.candidates[base]
        return sorted(name for name in {*ours, *theirs} if ours.get(name) != theirs.get(name))

    # ---- the tools

    def run(self, step):
        self.at = self.current
        if step.tool in self.refuse:
            return self.record(step, {"outcome": "blocked", "reason": "refused by the test"}, status="blocked")
        result = getattr(self, step.tool)(**step.params)
        seconds = self.seconds[step.params["tier"]] if step.tool == "compare_product" else 0
        if self.left is not None:
            self.left -= seconds
        self.record(step, result, status="blocked" if result.get("outcome") == "blocked" else "ok", seconds=seconds)

    def create_workspace(self):
        return {"outcome": "done"}

    def capture_product_reference(self):
        return {"outcome": self.reference, **({"problems": ["the film was not made"]} if self.reference == "failed" else {})}

    def seal_contract(self):
        self.checkpoint = {"phase": "frozen", "attempt": 0}
        return {"outcome": "done"}

    def start_from_original(self, level):
        names = {"narrow": self.need, "wide": self.wide, "all": tuple(ORIGINAL)}[level]
        files = {name: ORIGINAL[name] for name in names}
        if self.current is not None and files == self.candidates[self.current]:
            return {"outcome": "unchanged", "level": level}
        self.current = self.save(files, by="original", level=level)
        return {"outcome": "done", "candidate_id": self.current, "level": level}

    def files_of(self, state, candidate):
        return set(self.candidates[candidate])

    def compare_product(self, tier, hidden=True):
        if self.machine:
            return {**self.machine.pop(0), "tier": tier}
        if self.no_verdict:
            self.no_verdict -= 1
            return {"outcome": "not_compared", "tier": tier}
        try:
            good = self.renders(self.candidates[self.current], tier, hidden)
        except TypeError:  # (a test's own rule of what renders, which knows no hidden values)
            good = self.renders(self.candidates[self.current], tier)
        return {"outcome": self.outcomes[0] if good else self.outcomes[1], "tier": tier}

    def collect_product_coverage(self, skip=None):
        if skip:  # the caller's own reason to count nothing: nothing is rendered
            return {"outcome": "skipped", "reason": skip}
        return {"outcome": self.coverage, **({"reason": "no_counted_language"} if self.coverage == "skipped" else {})}

    def merge_identical_files(self, reason):
        held = self.candidates[self.current]
        changed = sorted(name for name in self.copies if name in held and held[name] != self.copies[name])
        if not changed:
            return {"outcome": "unchanged", "files": [], "kept": []}
        ties = [tie for tie in self.ties if tie["file"] in changed]
        self.current = self.save({**held, **{name: self.copies[name] for name in changed}}, by="copies", ties=ties)
        return {"outcome": "done", "candidate_id": self.current, "files": changed, "ties": ties}

    def layer(self):
        """The job's layer of repeated passages as the two tools read it from the journal."""
        return product_shared.layer(self.state())

    def find_repeated_passages(self, reason):
        # As the tool: one find a first candidate, one settle a layer, and no call for a group of a settled layer.
        if self.layer() is not None:
            return {"outcome": "blocked", "reason": "The job found the passages its units repeat already"}
        held = self.candidates[self.current]
        groups = [dict(group) for group in self.groups if all(name in held for name in group["files"])]
        if not groups:
            return {"outcome": "none", "candidate": self.current}
        return {"outcome": "done", "candidate": self.current, "groups": groups}

    def settle_repeated_passages(self, reason):
        found = self.layer()
        if found is None or found["settled"] is not None:
            return {"outcome": "blocked", "reason": "The job has no layer of repeated passages that is open"}
        held, was = self.candidates[self.current], self.candidates[found["candidate"]]
        kept = [group for group in self.groups
                if any(held.get(name) != was.get(name) for name in (*group["files"], group["file"]))]
        ties = [{"group": group["id"], "unit": unit, "needs": group["host"]}
                for group in kept for unit in group["units"] if unit != group["host"]]
        return {"outcome": "done", "candidate": self.current, "kept": [group["id"] for group in kept],
                "unchanged": [group["id"] for group in self.groups if group not in kept], "ties": ties}

    def called(self, request):
        """What a request of an author names: its unit, or its group of repeated passages (whose units
        the request names too, as the tool asks)."""
        if request.get("passages"):
            assert request["capabilities"] == GROUPS[request["passages"]]["units"], request
            return request["passages"], shares
        unit, = request["capabilities"]
        return unit, smaller

    def layered(self, ties=()):
        """The units' layers as the order asks them, with the edges the merged copies added."""
        self.tied = list(ties)
        return self.tied_layers if ties and self.tied_layers else self.layers

    def restore_candidate(self, candidate_id, reason):
        self.current = self.save(self.candidates[candidate_id])  # a new name for the same files
        return {"outcome": "done", "candidate_id": self.current}

    def open_group(self, passages):
        return not passages or product_shared.group(self.state(), passages) is not None

    def run_agent(self, role, capabilities, passages=None):
        if not self.open_group(passages):
            return {"outcome": "blocked", "reason": "passages names no group of repeated passages that is open"}
        unit, usual = self.called({"capabilities": capabilities, "passages": passages})
        if self.calls is not None:
            self.calls -= 1
        script = self.repairs[unit].pop(0) if role == "repair" else self.authors.get(unit, usual)
        if script == "rejected":
            return {"outcome": "rejected", "role": role}
        self.drafts = script(self.candidates[self.current], unit)
        return {"outcome": "completed", "role": role}

    def save_candidate(self, reason, restore_drafts=False):
        drafts, self.drafts = self.drafts, None
        if any(text == "REFUSED" for text in drafts.values()):
            return {"outcome": "rejected", "codes": ["integration_rejected", "product_other_unit"]}
        unchanged = drafts == self.candidates[self.current]
        self.current = self.save(drafts)
        return {"outcome": "done", "candidate_id": self.current, "unchanged": unchanged}

    def run_parallel_agents(self, group, requests, reason):
        if not all(self.open_group(request.get("passages")) for request in requests):
            return {"outcome": "blocked", "reason": "passages names no group of repeated passages that is open"}
        if self.calls is not None:
            self.calls -= 1
        base, merged, entries = self.candidates[self.current], dict(self.candidates[self.current]), []
        for number, request in enumerate(requests, 1):
            unit, usual = self.called(request)
            files = self.authors.get(unit, usual)(base, unit)
            entry = {"request": number, "status": "completed", "candidate_id": None}
            if any(text == "REFUSED" for text in files.values()):
                entry["not_saved"] = "refused"
            elif files == base:
                entry["not_saved"] = "its author changed no file"
            else:
                entry["candidate_id"] = self.save(files)
                for name in {*files, *base}:
                    if files.get(name) != base.get(name):
                        merged.pop(name, None)
                        if name in files:
                            merged[name] = files[name]
            entries.append(entry)
        if merged == base:
            return {"outcome": "no_candidate", "candidate_id": None, "requests": entries}
        self.current = self.save(merged)
        return {"outcome": "done", "candidate_id": self.current, "requests": entries}

    def revert_product_changes(self, reason, files, candidate_id, unit=None):
        held, target = dict(self.candidates[self.current]), self.candidates[candidate_id]
        put = sorted(name for name in files if held.get(name) != target.get(name))
        if not put:
            return {"outcome": "unchanged", "files": []}
        for name in put:
            held.pop(name, None)
            if name in target:
                held[name] = target[name]
        self.current = self.save(held, by="revert")
        return {"outcome": "done", "candidate_id": self.current, "files": put, **({"unit": unit} if unit else {})}

    def deliver(self, reason, require="any"):
        """As the job's delivery decides: on the comparisons of the delivered commands (with ``strict`` of
        every declared tier) that are evidence for the files the job holds, where it runs now."""
        seen = [self.evidence(tier) for tier in ((["probe"] if self.probe and self.strict else []) + ["full"])]
        if any(found is None or found["outcome"] == "not_compared" for found in seen):
            return {"outcome": "blocked", "reason": "No comparison of a full command of the product contract on the current code"}
        good = all(found["outcome"] in ("identical", "within_tolerance") for found in seen)
        if not good and require == "succeeded":
            return {"outcome": "blocked", "reason": "Not delivered: require succeeded asks for a succeeded delivery"}
        self.delivered = self.current
        return {"outcome": "succeeded" if good else "delivered_with_failures", "candidate": self.current}


class Order(unittest.TestCase):
    def play(self, job, steps=200, resume_each=False):
        """Drive ``job`` by the strategy until it ends; returns what ended it (DONE or a Stop)."""
        patches = [patch.object(product, "units", lambda state, ties=(): job.layered(ties)),
                   patch.object(product, "changes", job.changes), patch.object(product, "files_of", job.files_of),
                   patch.object(product, "unit_files", lambda state, unit: set(UNITS[unit])),
                   patch.object(product, "_authorable", lambda state, role: job.calls is None or job.calls > 0),
                   patch.object(product, "_evidence", lambda state, tier: job.evidence(tier)),
                   patch.object(product, "_left", lambda state: job.left), patch.object(product, "orphans", job.orphans),
                   patch.object(freeze, "order", lambda config: ORDER)]
        for item in patches:
            item.start()
            self.addCleanup(item.stop)
        self.job = job
        for _ in range(steps):
            step = product.next_step(job.state())
            if not isinstance(step, strategies.Step):
                return step
            self.assertEqual(step.caller, "strategy:product")
            if resume_each:  # a worker that died after every step: the next session finds the same step
                job.resume()
                self.assertEqual(product.next_step(job.state()), step)
            job.run(step)
        self.fail("The order did not end: " + ", ".join(self.tools()[-12:]))

    def tools(self):
        """The job's steps by name; without the step that counts what the original runs where it had nothing
        to count (it rendered nothing), without the merge of copies of a job that has none (it changes nothing)
        and without the find of repeated passages of a job whose units repeat nothing (it changes nothing either)."""
        return [line["tool"] + (":" + line["params"]["tier"] if "tier" in line["params"] else "")
                + (":declared" if line["params"].get("hidden") is False else "")
                + (":" + line["params"]["role"] if line["tool"] == "run_agent" else "") for line in self.job.history
                if (line["tool"], line["result"].get("outcome")) not in ((product.COVERAGE, "skipped"),
                                                                         ("merge_identical_files", "unchanged"),
                                                                         (product.PASSAGES, "none"))]

    def delivered(self):
        return self.job.candidates[self.job.delivered]

    def reduced(self):
        """The units whose files the delivered candidate holds other than the original's."""
        files = self.delivered()
        return [unit for unit, names in UNITS.items() if any(files.get(name) != ORIGINAL[name] for name in names)]

    def test_a_harmless_reduction_is_kept_and_delivered(self):
        self.assertEqual(self.play(Job(layers=[["unit-driver"]])), strategies.DONE)
        self.assertEqual(self.tools(), [*ORDER, *START, "run_agent:implement",
                                        "save_candidate", "compare_product:probe", "compare_product:full", "deliver"])
        self.assertEqual(self.delivered(), {"render.sh": "driver smaller", "a.c": "scene a", "b.c": "scene b",
                                            "c.c": "scene c"})  # and what no render reads is not in it

    def test_a_layer_of_units_is_reduced_at_once_and_rendered_once(self):
        self.assertEqual(self.play(Job()), strategies.DONE)
        self.assertEqual(self.tools(), [*ORDER, *START, "run_agent:implement",
                                        "save_candidate", "compare_product:probe", "run_parallel_agents",
                                        "compare_product:probe", "compare_product:full", "deliver"])
        group = next(line for line in self.job.history if line["tool"] == "run_parallel_agents")
        self.assertEqual(group["params"]["requests"], [{"role": "implement", "capabilities": [unit]} for unit in LAYERS[1]])
        self.assertEqual(group["params"]["group"], "split")
        self.assertEqual(self.reduced(), ["unit-driver", "unit-a", "unit-b", "unit-c"])

    def test_a_change_that_alters_the_product_is_its_unit_s_and_is_put_back_while_the_others_stay(self):
        job = Job(authors={"unit-b": wrong}, repairs={"unit-b": [nothing, nothing]})
        self.assertEqual(self.play(job), strategies.DONE)
        after = self.tools()[self.tools().index("run_parallel_agents") + 1:]
        self.assertEqual(after, [
            "compare_product:probe",                               # the layer's product differs
            "revert_product_changes",                              # back to what rendered it
            "revert_product_changes", "compare_product:probe",     # unit-a alone: identical
            "revert_product_changes", "compare_product:probe",     # unit-b alone: differs
            "run_agent:repair", "save_candidate",                  # its author again, who changes nothing
            "run_agent:repair", "save_candidate",                  # and once more
            "revert_product_changes",                              # put back
            "revert_product_changes", "compare_product:probe",     # unit-c alone: identical
            "compare_product:full", "deliver"])
        self.assertEqual(self.reduced(), ["unit-driver", "unit-a", "unit-c"])
        self.assertEqual(self.delivered()["b.c"], "scene b")
        # The reverts name what they are of, for whoever reads which unit was put back.
        reverts = [(line["params"].get("unit"), line["result"]["files"]) for line in job.history
                   if line["tool"] == "revert_product_changes"]
        self.assertEqual(reverts, [(None, ["a.c", "b.c", "c.c"]), ("unit-a", ["a.c"]), ("unit-b", ["b.c"]),
                                   ("unit-b", ["b.c"]), ("unit-c", ["c.c"])])
        repairs = [line["params"] for line in job.history if line["tool"] == "run_agent" and line["params"]["role"] == "repair"]
        self.assertEqual(repairs, [{"role": "repair", "capabilities": ["unit-b"]}] * 2)

    def test_a_repair_that_takes_the_fault_out_keeps_the_unit_s_reduction(self):
        job = Job(authors={"unit-b": wrong}, repairs={"unit-b": [nothing, fixed]})
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.reduced(), ["unit-driver", "unit-a", "unit-b", "unit-c"])
        self.assertEqual(self.delivered()["b.c"], "scene b smaller")
        self.assertEqual(self.tools().count("run_agent:repair"), 2)

    def test_two_units_that_alter_the_product_in_one_layer_are_both_put_back(self):
        job = Job(authors={"unit-a": wrong, "unit-c": wrong}, repairs={"unit-a": [nothing, nothing], "unit-c": ["rejected", nothing]})
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.reduced(), ["unit-driver", "unit-b"])
        self.assertEqual(self.tools().count("run_agent:repair"), 4)

    def test_the_one_unit_of_a_layer_that_alters_the_product_is_repaired_or_put_back(self):
        job = Job(authors={"unit-driver": wrong}, repairs={"unit-driver": [nothing, nothing]}, layers=[["unit-driver"], ["unit-a"]])
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.reduced(), ["unit-a"])
        self.assertEqual(self.tools()[6:13], ["run_agent:implement", "save_candidate", "compare_product:probe",
                                              "run_agent:repair", "save_candidate", "run_agent:repair", "save_candidate"])

    def test_a_file_an_author_removed_and_one_it_added_are_the_unit_s_change(self):
        job = Job(authors={"unit-a": removes, "unit-b": wrong}, repairs={"unit-b": [nothing, nothing]})
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.delivered(), {"render.sh": "driver smaller", "unit-a.new": "merged", "b.c": "scene b",
                                            "c.c": "scene c smaller"})

    def test_a_difference_only_the_delivered_size_shows_is_found_unit_by_unit_at_that_size(self):
        job = Job(authors={"unit-b": large_only})
        self.assertEqual(self.play(job), strategies.DONE)
        after = self.tools()[self.tools().index("run_parallel_agents") + 1:]
        self.assertEqual(after, [
            "compare_product:probe",                              # the quick render is identical
            "compare_product:full",                               # a delivered one is not
            "revert_product_changes",                             # the first candidate's files, which rendered it
            "revert_product_changes", "compare_product:full",     # unit-driver
            "revert_product_changes", "compare_product:full",     # unit-a
            "revert_product_changes", "compare_product:full",     # unit-b: differs, no repair at this size
            "revert_product_changes",
            "revert_product_changes", "compare_product:full",     # unit-c
            "compare_product:probe",                              # what is left was never rendered by the quick command
            "deliver"])
        self.assertEqual(self.reduced(), ["unit-driver", "unit-a", "unit-c"])
        self.assertNotIn("run_agent:repair", self.tools())
        self.assertEqual(job.history[-1]["params"]["require"], "succeeded")

    def levels(self):
        return [(line["params"]["level"], line["result"]["outcome"]) for line in self.job.history
                if line["tool"] == "start_from_original"]

    def test_a_first_candidate_that_does_not_render_the_product_climbs_the_ladder_of_the_need_set(self):
        # The wide set holds what the render also needs (a file of a directory it listed).
        job = Job(reads_everything=True, layers=[["unit-driver"]], wide=tuple(ORIGINAL))
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools()[3:8], ["start_from_original", "compare_product:probe", "start_from_original",
                                             "compare_product:probe", "compare_product:full"])
        self.assertEqual(self.levels(), [("narrow", "done"), ("wide", "done")])
        self.assertEqual(self.delivered()["docs.md"], "unused")
        self.assertEqual(self.reduced(), ["unit-driver"])
        # A level that holds no file more is passed over without a render: here wide is narrow, and all helps.
        job = Job(reads_everything=True, layers=[["unit-driver"]])
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools()[3:9], ["start_from_original", "compare_product:probe", "start_from_original",
                                             "start_from_original", "compare_product:probe", "compare_product:full"])
        self.assertEqual(self.levels(), [("narrow", "done"), ("wide", "unchanged"), ("all", "done")])
        self.assertEqual(self.delivered()["docs.md"], "unused")

    def test_where_the_trace_could_not_follow_the_render_the_level_after_narrow_is_every_tracked_file(self):
        for name in product.BEYOND:
            with self.subTest(unseen=name), patch.object(product, "unseen", lambda state: {name, "orphans"}):
                job = Job(reads_everything=True, layers=[["unit-driver"]], wide=("render.sh", "a.c", "b.c", "c.c", "docs.md"))
                self.assertEqual(self.play(job), strategies.DONE)
                self.assertEqual(self.levels(), [("narrow", "done"), ("all", "done")])  # the level wide is not tried
                self.assertEqual(product.ladder(job.state()), ("narrow", "all"))
        # What a process outside the trace's tree read is in the need set already: the ladder is the usual one.
        with patch.object(product, "unseen", lambda state: {"orphans"}):
            job = Job(reads_everything=True, layers=[["unit-driver"]], wide=("render.sh", "a.c", "b.c", "c.c", "docs.md"))
            self.assertEqual(self.play(job), strategies.DONE)
            self.assertEqual(self.levels(), [("narrow", "done"), ("wide", "done")])
        # Read from the graph the freeze left; a job that recorded none has seen nothing of the kind.
        with tempfile.TemporaryDirectory() as directory:
            state = types.SimpleNamespace(job_dir=Path(directory))
            self.assertEqual((product.unseen(state), product.ladder(state)), (set(), product.LADDER))
            (Path(directory) / "product").mkdir()
            (Path(directory) / "product" / "graph.json").write_text(json.dumps({"unseen": ["mount", "orphans"], "steps": []}))
            self.assertEqual((product.unseen(state), product.ladder(state)), ({"mount", "orphans"}, ("narrow", "all")))
            (Path(directory) / "product" / "graph.json").write_text("not json")
            self.assertEqual(product.unseen(state), set())

    # ---- the copies among the files, merged as one change of its own before any author is called

    def test_copies_are_merged_before_the_first_author_call_and_compared_like_any_change(self):
        job = Job(copies={"b.c": "include a.c", "c.c": "include a.c"}, layers=[["unit-driver"]])
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools(), [*ORDER, *START, "merge_identical_files", "compare_product:probe", "run_agent:implement",
                                        "save_candidate", "compare_product:probe", "compare_product:full", "deliver"])
        self.assertEqual(self.delivered(), {"render.sh": "driver smaller", "a.c": "scene a", "b.c": "include a.c", "c.c": "include a.c"})
        # Every job is asked, once, after its first candidate rendered every command; one with no copy is left as it was.
        job = Job(layers=[["unit-driver"]])
        self.assertEqual(self.play(job), strategies.DONE)
        merges = [(index, line["result"]) for index, line in enumerate(job.history) if line["tool"] == "merge_identical_files"]
        self.assertEqual(merges, [(7, {"outcome": "unchanged", "files": [], "kept": []})])  # after the counting render
        # Nothing is compared for it: the units repeat no passage either, and the first author is called.
        self.assertEqual([line["tool"] for line in job.history[8:10]], ["find_repeated_passages", "run_agent"])

    def test_copies_whose_merge_alters_the_product_are_found_by_halving_and_put_back(self):
        # Four copies; merging c.c alters the product (what it includes is not what it held), the others do not.
        job = Job(copies={"a.c": "include x", "b.c": "include x", "c.c": "include x WRONG", "docs.md": "include x"},
                  need=("render.sh", "a.c", "b.c", "c.c", "docs.md"), layers=[["unit-driver"]])
        self.assertEqual(self.play(job), strategies.DONE)
        delivered = self.delivered()
        self.assertEqual({name: delivered[name] for name in ("a.c", "b.c", "c.c", "docs.md")},
                         {"a.c": "include x", "b.c": "include x", "c.c": "scene c", "docs.md": "include x"})
        self.assertEqual(delivered["render.sh"], "driver smaller")
        # Each trial is a revert (or two) and one comparison; no trial is made twice, and no author is called before
        # the copies are settled.
        before = self.tools()[:self.tools().index("run_agent:implement")]
        trials = before[before.index("merge_identical_files") + 1:]
        self.assertEqual(set(trials), {"revert_product_changes", "compare_product:probe"})
        self.assertLessEqual(trials.count("compare_product:probe"), 6)
        compared = [tuple(sorted(job.candidates[line["candidate"]].items())) for line in job.history
                    if line["tool"] == "compare_product" and line["params"]["tier"] == "probe"]
        self.assertEqual(len(compared), len(set(compared)))  # each set of files rendered once
        # Where every copy's merge alters the product, the job goes on from the first candidate's files.
        job = Job(copies={"b.c": "include x WRONG", "c.c": "include y WRONG"}, layers=[["unit-driver"]])
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.delivered(), {"render.sh": "driver smaller", "a.c": "scene a", "b.c": "scene b", "c.c": "scene c"})

    def test_merged_copies_are_a_change_like_a_unit_s_at_the_delivered_size(self):
        # The merge shows only at the delivered size: with the units it is taken alone there, and put back.
        job = Job(copies={"b.c": "include a LARGE"}, layers=[["unit-driver"]])
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.delivered(), {"render.sh": "driver smaller", "a.c": "scene a", "b.c": "scene b", "c.c": "scene c"})
        reverts = [line["params"] for line in job.history if line["tool"] == "revert_product_changes"]
        self.assertIn("The change of the merged copies alone, on what renders the product", [item["reason"] for item in reverts])
        self.assertNotIn("run_agent:repair", self.tools())
        # And one that holds at every size stays, beside a unit that is put back at the delivered size.
        job = Job(copies={"b.c": "include a"}, layers=[["unit-driver"]], authors={"unit-driver": large_only})
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.delivered(), {"render.sh": "driver", "a.c": "scene a", "b.c": "include a", "c.c": "scene c"})

    def test_a_journal_line_lost_after_the_merge_of_copies_is_not_asked_for_again(self):
        job = Job(copies={"b.c": "include a.c"}, layers=[["unit-driver"]], ties=[{"file": "b.c", "unit": "unit-b", "needs": "unit-a"}])
        self.until(job, "merge_identical_files")
        job.run(product.next_step(job.state()))
        self.assertEqual(job.lose_line()["tool"], "merge_identical_files")
        job.resume()
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertNotIn("merge_identical_files", self.tools())
        self.assertEqual(self.delivered()["b.c"], "include a.c")
        self.assertEqual(job.tied, [("unit-b", "unit-a")])  # what the lost line said of the units: the candidate's record holds it

    def test_the_unit_of_a_merged_copy_is_worked_on_after_the_unit_of_the_file_it_includes(self):
        # b.c becomes one line that includes a.c: the author of unit-b would read a file unit-a's author is
        # changing at the same time. The merge says so, and the layers are cut with it.
        tie = {"file": "b.c", "unit": "unit-b", "needs": "unit-a"}
        job = Job(copies={"b.c": "include a.c"}, ties=[tie], layers=[["unit-a", "unit-b"]], tied_layers=[["unit-a"], ["unit-b"]])
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(job.tied, [("unit-b", "unit-a")])
        calls = [line["params"]["capabilities"] for line in job.history if line["tool"] == "run_agent"]
        self.assertEqual((calls, "run_parallel_agents" in self.tools()), ([["unit-a"], ["unit-b"]], False))
        # A job whose merge ties no unit, and one with no copy, cut the layers as the plan has them.
        for job in (Job(copies={"b.c": "include a.c"}, layers=[["unit-a", "unit-b"]], tied_layers=[["unit-a"], ["unit-b"]]),
                    Job(ties=[tie], layers=[["unit-a", "unit-b"]], tied_layers=[["unit-a"], ["unit-b"]])):
            self.assertEqual(self.play(job), strategies.DONE)
            self.assertEqual((job.tied, "run_parallel_agents" in self.tools()), ([], True))
        # Only the copies that stay merged tie units: c.c's merge alters the product and is put back.
        job = Job(copies={"b.c": "include a.c", "c.c": "include a.c WRONG"}, layers=[["unit-driver"]],
                  ties=[tie, {"file": "c.c", "unit": "unit-c", "needs": "unit-a"}])
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual((job.tied, self.delivered()["c.c"]), ([("unit-b", "unit-a")], "scene c"))

    # ---- the passages that files of several units repeat, each group moved into one file before any unit's author

    def test_a_group_of_repeated_passages_has_one_author_before_the_units_and_ties_its_other_units_to_its_host(self):
        job = Job(groups=[SHARED], tied_layers=[["unit-driver"], ["unit-a", "unit-c"], ["unit-b"]])
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools(), [
            *ORDER, *START, "find_repeated_passages",
            "run_agent:implement", "save_candidate", "compare_product:probe",   # the group's author, compared like any change
            "compare_product:full",                                             # and by the delivered command, before any unit
            "settle_repeated_passages",
            "run_agent:implement", "save_candidate", "compare_product:probe",   # the driver
            "run_parallel_agents", "compare_product:probe",                     # the host of the group, and unit-c
            "run_agent:implement", "save_candidate", "compare_product:probe",   # the group's other unit, after its host
            "compare_product:full", "deliver"])
        calls = [line["params"] for line in job.history if line["tool"] == "run_agent"]
        self.assertEqual(calls[0], {"role": "implement", "capabilities": ["unit-a", "unit-b"], "passages": "passages-1"})
        self.assertEqual([call["capabilities"] for call in calls[1:]], [["unit-driver"], ["unit-b"]])
        self.assertEqual(job.tied, [("unit-b", "unit-a")])
        self.assertEqual(self.delivered(), {"render.sh": "driver smaller", "a.c": "scene a shared smaller",
                                            "b.c": "scene b shared smaller", "c.c": "scene c smaller",
                                            "shared_1.inc": "what they repeat"})
        # The steps' names are the tools' own.
        self.assertEqual((product.PASSAGES, product.SETTLED), (product_shared.FIND, product_shared.SETTLE))

    def test_groups_are_written_at_once_and_one_whose_change_alters_the_product_is_put_back_alone(self):
        job = Job(groups=[SHARED, OTHER], authors={"passages-2": shares_wrong}, repairs={"passages-2": [nothing, nothing]},
                  tied_layers=[["unit-driver", "unit-a", "unit-c"], ["unit-b"]])
        self.assertEqual(self.play(job), strategies.DONE)
        first = self.tools().index("find_repeated_passages")
        self.assertEqual(self.tools()[first + 1:first + 15], [
            "run_parallel_agents", "compare_product:probe",        # both groups at once: the product differs
            "revert_product_changes",                              # back to what rendered it
            "revert_product_changes", "compare_product:probe",     # the first group alone: identical
            "revert_product_changes",                              # the second on top: the layer's files, which differ
            "run_agent:repair", "save_candidate",                  # its author again, who changes nothing
            "run_agent:repair", "save_candidate",                  # and once more
            "revert_product_changes",                              # put back
            "compare_product:full",                                # the group that stayed, by the delivered command
            "settle_repeated_passages",
            "run_parallel_agents"])                                # then the units
        group = next(line for line in job.history if line["tool"] == "run_parallel_agents")
        self.assertEqual(group["params"]["requests"], [
            {"role": "implement", "capabilities": ["unit-a", "unit-b"], "passages": "passages-1"},
            {"role": "implement", "capabilities": ["unit-c", "unit-driver"], "passages": "passages-2"}])
        self.assertIn("groups of repeated passages", group["params"]["reason"])
        reverts = [(line["params"].get("unit"), line["result"]["files"]) for line in job.history
                   if line["tool"] == "revert_product_changes"]
        self.assertEqual(reverts, [(None, ["a.c", "b.c", "c.c", "render.sh", "shared_1.inc", "shared_2.inc"]),
                                   ("passages-1", ["a.c", "b.c", "shared_1.inc"]),
                                   ("passages-2", ["c.c", "render.sh", "shared_2.inc"]),
                                   ("passages-2", ["c.c", "render.sh", "shared_2.inc"])])
        repairs = [line["params"] for line in job.history if line["tool"] == "run_agent" and line["params"]["role"] == "repair"]
        self.assertEqual(repairs, [{"role": "repair", "capabilities": ["unit-c", "unit-driver"], "passages": "passages-2"}] * 2)
        settled = next(line["result"] for line in job.history if line["tool"] == "settle_repeated_passages")
        self.assertEqual((settled["kept"], settled["unchanged"]), (["passages-1"], ["passages-2"]))
        # Only the group that stays ties its units; the other's files are the original's for their units' authors.
        self.assertEqual(job.tied, [("unit-b", "unit-a")])
        self.assertEqual(self.delivered(), {"render.sh": "driver smaller", "a.c": "scene a shared smaller",
                                            "b.c": "scene b shared smaller", "c.c": "scene c smaller",
                                            "shared_1.inc": "what they repeat"})

    def test_a_group_s_repair_that_takes_the_fault_out_keeps_the_group_s_change(self):
        job = Job(groups=[SHARED], authors={"passages-1": shares_wrong}, repairs={"passages-1": [nothing, fixed]},
                  layers=[["unit-driver"]], tied_layers=[["unit-driver"]])
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools().count("run_agent:repair"), 2)
        self.assertEqual(self.delivered()["shared_1.inc"], "what they repeat smaller")
        self.assertEqual(job.tied, [("unit-b", "unit-a")])
        saves = [line["params"]["reason"] for line in job.history if line["tool"] == "save_candidate"]
        self.assertEqual(saves[:2], ["The repeated passages of the group passages-1, moved into one file",
                                     "The repair of the group of repeated passages passages-1"])

    def test_a_group_no_repair_helps_is_put_back_and_the_layer_is_settled_all_the_same(self):
        job = Job(groups=[SHARED], authors={"passages-1": shares_wrong}, repairs={"passages-1": ["rejected", nothing]},
                  layers=[["unit-a", "unit-b"]])
        self.assertEqual(self.play(job), strategies.DONE)
        settled = next(line["result"] for line in job.history if line["tool"] == "settle_repeated_passages")
        self.assertEqual((settled["kept"], settled["unchanged"], settled["ties"]), ([], ["passages-1"], []))
        put = [line["params"]["reason"] for line in job.history if line["tool"] == "revert_product_changes"]
        self.assertEqual(put, ["The change of the group of repeated passages passages-1 alters the product: its files are put back"])
        # Its units are as the plan has them: one layer, both at once, on the original's files.
        self.assertEqual((job.tied, "run_parallel_agents" in self.tools()), ([], True))
        self.assertEqual(self.delivered(), {"render.sh": "driver", "a.c": "scene a smaller", "b.c": "scene b smaller", "c.c": "scene c"})

    def test_a_group_whose_author_changes_nothing_is_no_change_and_is_not_compared(self):
        job = Job(groups=[SHARED], authors={"passages-1": nothing}, layers=[["unit-driver"]])
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools(), [*ORDER, *START, "find_repeated_passages", "run_agent:implement", "save_candidate",
                                        "settle_repeated_passages", "run_agent:implement", "save_candidate",
                                        "compare_product:probe", "compare_product:full", "deliver"])
        self.assertEqual(job.tied, [])

    def test_the_layer_of_repeated_passages_has_one_next_step_in_every_state(self):
        # A worker that died after every step: the next session finds the same step, through the groups, their
        # comparison one at a time, a repair, the settle and the units.
        job = Job(groups=[SHARED, OTHER], authors={"passages-2": shares_wrong}, repairs={"passages-2": [nothing, fixed]},
                  tied_layers=[["unit-a", "unit-c"], ["unit-b", "unit-driver"]])
        self.assertEqual(self.play(job, resume_each=True), strategies.DONE)
        self.assertEqual(job.tied, [("unit-b", "unit-a"), ("unit-driver", "unit-c")])
        self.assertEqual(sorted(self.delivered()), ["a.c", "b.c", "c.c", "render.sh", "shared_1.inc", "shared_2.inc"])

    def test_groups_beyond_one_parallel_call_are_taken_in_turns_and_those_settled_stay_when_no_author_can_start(self):
        # Two groups, one request a call: the first group's author is called and its change compared; then the
        # owner's limits allow no further author. The layer is settled with what stayed, and no unit is called.
        with patch.object(product, "GROUP", 1):
            job = Job(groups=[SHARED, OTHER], calls=1)
            self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools(), [*ORDER, *START, "find_repeated_passages", "run_agent:implement", "save_candidate",
                                        "compare_product:probe", "compare_product:full", "settle_repeated_passages", "deliver"])
        self.assertEqual(self.delivered(), {"render.sh": "driver", "a.c": "scene a shared", "b.c": "scene b shared",
                                            "c.c": "scene c", "shared_1.inc": "what they repeat"})
        # With no author at all, the groups are found and settled as they were found, and the original is delivered.
        job = Job(groups=[SHARED], calls=0)
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools(), [*ORDER, *START, "find_repeated_passages", "settle_repeated_passages", "deliver"])

    def test_a_layer_that_was_settled_calls_no_group_s_author_when_the_job_goes_on_with_more_to_spend(self):
        # The owner's limits ended the layer after the first group (the second had no call), or before a group's
        # repair. The job goes on in a new session with more to spend: the layer is settled, the tool would
        # refuse a call for a group, and the order asks for none; the units are called as ever.
        for groups, authors in (([SHARED, OTHER], {}), ([SHARED], {"passages-1": shares_wrong})):
            with self.subTest(groups=len(groups)), patch.object(product, "GROUP", 1):
                job = Job(groups=groups, authors=authors, calls=1, layers=[["unit-driver"]])
                self.assertEqual(self.until(job, "deliver").tool, "deliver")
                settled = [line["tool"] for line in job.history].index("settle_repeated_passages")
                job.calls = None
                job.resume()
                self.assertEqual(self.play(job), strategies.DONE)
                after = [line["params"] for line in job.history[settled:] if line["tool"] in product.AUTHORS]
                self.assertEqual(after, [{"role": "implement", "capabilities": ["unit-driver"]}])
                self.assertEqual(self.delivered()["render.sh"], "driver smaller")
                self.assertEqual("shared_1.inc" in self.delivered(), not authors)  # the first group's change stays; a wrong one was put back

    def test_a_group_s_change_is_a_change_like_a_unit_s_at_the_delivered_size(self):
        # The shared file alters only what the delivered size shows: found one change at a time at that size,
        # on the first candidate's files, and put back; the driver's reduction stays.
        def large(files, group):
            return {**shares(files, group), "shared_1.inc": "what they repeat LARGE"}
        job = Job(groups=[SHARED], authors={"passages-1": large}, layers=[["unit-driver"]])
        self.assertEqual(self.play(job), strategies.DONE)
        reverts = [line["params"]["reason"] for line in job.history if line["tool"] == "revert_product_changes"]
        self.assertIn("The change of the group of repeated passages passages-1 alone, on what renders the product", reverts)
        self.assertEqual(self.delivered(), {"render.sh": "driver smaller", "a.c": "scene a", "b.c": "scene b", "c.c": "scene c"})

    def test_repeated_passages_are_not_looked_for_once_an_author_was_called(self):
        # A job that goes on from a journal in which an author was called before the find: the layer comes too late.
        job = Job(groups=[SHARED], layers=[["unit-driver"]])
        self.until(job, "find_repeated_passages")
        job.by_hand("run_agent", role="implement", capabilities=["unit-driver"])
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertNotIn("find_repeated_passages", [line["tool"] for line in job.history])
        self.assertEqual(self.reduced(), ["unit-driver"])
        # A journal line lost after the find: the step is asked again (it made no candidate), and the order goes on.
        job = Job(groups=[SHARED], layers=[["unit-driver"]])
        self.until(job, "find_repeated_passages")
        job.run(product.next_step(job.state()))
        self.assertEqual(job.lose_line()["tool"], "find_repeated_passages")
        job.resume()
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools().count("find_repeated_passages"), 1)
        self.assertEqual(self.delivered()["shared_1.inc"], "what they repeat")

    def test_a_unit_s_later_change_of_a_group_s_file_is_the_unit_s_at_the_delivered_size_and_the_group_stays(self):
        # The group stayed at the quick size; then the host's author changed a file of the group in a way that only
        # the delivered size shows. The last candidate holds that file with both changes. The group's change is
        # taken from the candidate its layer left, so it is found harmless and stays; the unit's change on top of
        # it is found and put back, alone: the other unit keeps its reduction, and the shared file is delivered.
        job = Job(groups=[SHARED], authors={"unit-a": large_only},
                  tied_layers=[["unit-driver"], ["unit-a", "unit-c"], ["unit-b"]])
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.delivered(), {"render.sh": "driver smaller", "a.c": "scene a shared", "b.c": "scene b shared smaller",
                                            "c.c": "scene c smaller", "shared_1.inc": "what they repeat"})
        layer = next(line["result"]["candidate"] for line in job.history if line["tool"] == "settle_repeated_passages")
        alone = [line["params"] for line in job.history if line["tool"] == "revert_product_changes"
                 and line["params"].get("unit") == "passages-1"]
        self.assertEqual([(params["files"], params["candidate_id"]) for params in alone],
                         [(["a.c", "b.c", "shared_1.inc"], layer)])  # laid once, from its own candidate, and never put back

    def test_the_order_goes_by_the_find_and_the_settle_the_journal_holds_whoever_took_them(self):
        # The two tools take one find and one settle a first candidate and refuse a second (the model job's do too).
        # A find an owner took by hand before the order merged the copies ran on other files than the order goes
        # on from: it is the layer's all the same, and the order asks for no second one.
        job = Job(groups=[SHARED], layers=[["unit-driver"]], copies={"c.c": "#include a.c"})
        self.until(job, "merge_identical_files")
        job.by_hand("find_repeated_passages", reason="By hand")
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual([line["status"] for line in job.history if line["tool"] == "find_repeated_passages"], ["ok"])
        self.assertEqual(self.delivered()["shared_1.inc"], "what they repeat")
        self.assertEqual(self.delivered()["c.c"], "#include a.c")
        # A settle by hand, before any group's author was called: the layer is closed, no group is called, and the
        # units are reduced as ever.
        job = Job(groups=[SHARED], layers=[["unit-driver"]])
        self.until(job, "run_agent")
        job.by_hand("settle_repeated_passages", reason="By hand")
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual([line["params"] for line in job.history if line["tool"] in product.AUTHORS],
                         [{"role": "implement", "capabilities": ["unit-driver"]}])
        self.assertEqual({line["status"] for line in job.history}, {"ok"})
        self.assertEqual(self.delivered(), {"render.sh": "driver smaller", "a.c": "scene a", "b.c": "scene b", "c.c": "scene c"})
        # A find by hand after an author was called is too late for the order: it calls no group, and it settles
        # the layer that find left open at once, so that the saves of the units are measured by unit.
        job = Job(groups=[SHARED], layers=[["unit-driver"], ["unit-c"]])
        self.until(job, "find_repeated_passages")
        job.by_hand("run_agent", role="implement", capabilities=["unit-driver"])
        job.by_hand("save_candidate", reason="By hand", restore_drafts=True)
        job.by_hand("find_repeated_passages", reason="By hand")
        self.assertEqual(product.next_step(job.state()).tool, "settle_repeated_passages")
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual({line["status"] for line in job.history}, {"ok"})
        self.assertNotIn("passages", json.dumps([line["params"] for line in job.history if line["tool"] in product.AUTHORS]))
        self.assertEqual(job.layer()["settled"]["kept"], [])
        self.assertEqual(self.reduced(), ["unit-driver", "unit-c"])

    def test_a_settled_layer_whose_comparison_comes_out_otherwise_later_is_put_back_and_never_asked_again(self):
        # The layer was settled with its group kept. A later comparison of the same files comes out different
        # (a render that does not repeat, a comparison by hand): the order puts the group's change back without
        # its author (the layer is settled: the tool would refuse a repair) and takes the settle the journal holds,
        # whatever the job held when it was taken. No step is refused and the job delivers.
        job = Job(groups=[SHARED], layers=[["unit-driver"]])
        self.until(job, "settle_repeated_passages")
        job.run(product.next_step(job.state()))
        job.machine = [{"outcome": "different"}]
        job.by_hand("compare_product", tier="probe")
        job.resume()
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual({line["status"] for line in job.history}, {"ok"})
        after = [line["tool"] + (":" + line["params"]["role"] if line["tool"] == "run_agent" else "")
                 for line in job.history[[line["tool"] for line in job.history].index("settle_repeated_passages") + 1:]]
        self.assertEqual(after, ["compare_product", "revert_product_changes", "run_agent:implement", "save_candidate",
                                 "compare_product", "compare_product", "deliver"])
        self.assertEqual(self.delivered(), {"render.sh": "driver smaller", "a.c": "scene a", "b.c": "scene b", "c.c": "scene c"})
        # The same where it is the merge of the copies that comes out otherwise: the copies are put back, so the
        # group's call on record ran on other files than the order goes on from. It is not asked a second time.
        job = Job(groups=[SHARED], layers=[["unit-driver"]], copies={"c.c": "#include a.c"})
        merged = self.until(job, "find_repeated_passages") and job.current
        self.until(job, "settle_repeated_passages")
        job.run(product.next_step(job.state()))
        job.by_hand("restore_candidate", candidate_id=merged, reason="By hand")
        job.machine = [{"outcome": "different"}]
        job.by_hand("compare_product", tier="probe")
        job.resume()
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual({line["status"] for line in job.history}, {"ok"})
        self.assertEqual(sum(1 for line in job.history if line["params"].get("passages")), 1)
        self.assertEqual(self.delivered(), {"render.sh": "driver smaller", "a.c": "scene a", "b.c": "scene b", "c.c": "scene c"})
        # The rule itself: a call of a settled layer's group is taken where the journal holds it on the files the
        # order goes on from, and on no others; a unit's call that can start is taken whatever the journal holds.
        state = job.state()
        walk = product._Walk(state)
        walk.groups, walk.settled = {"passages-1": ["unit-a", "unit-b"]}, True
        call = next(line for line in job.history if line["params"].get("passages"))
        request = {"role": "implement", "capabilities": ["unit-a", "unit-b"], "passages": "passages-1"}
        taken = [product._open(walk, state, "implement", names, "run_agent", asked, on)
                 for names, asked, on in ((["passages-1"], request, call["candidate"]), (["passages-1"], request, job.current),
                                          (["unit-c"], {"role": "implement", "capabilities": ["unit-c"]}, job.current))]
        self.assertEqual(taken, [True, False, True])

    def test_every_turn_of_groups_is_taken_and_two_groups_of_the_same_units_are_two_steps(self):
        # Three groups, two requests a call: a parallel call for the first two, then one call for the third; all
        # stay. (Groups of the same units are told apart by their id: on a film, most groups have the same two.)
        third = {"id": "passages-3", "host": "unit-a", "units": ["unit-a", "unit-b"], "files": ["a.c", "b.c"], "file": "shared_3.inc"}
        twin = {**SHARED, "files": ["a.c"]}  # (the model's groups share no file, as the finder's)
        with patch.dict(GROUPS, {"passages-1": twin, "passages-3": {**third, "files": ["b.c"]}}), patch.object(product, "GROUP", 2):
            job = Job(groups=[twin, OTHER, {**third, "files": ["b.c"]}], layers=[["unit-driver"]])
            self.assertEqual(self.play(job), strategies.DONE)
            calls = [line for line in job.history if line["tool"] in product.AUTHORS]
            self.assertEqual([(line["tool"], [request.get("passages") for request in line["params"].get("requests") or [line["params"]]])
                              for line in calls],
                             [("run_parallel_agents", ["passages-1", "passages-2"]), ("run_agent", ["passages-3"]),
                              ("run_agent", [None])])
            self.assertEqual(job.layer()["settled"]["kept"], ["passages-1", "passages-2", "passages-3"])
            # The same call of the same units for another group is another step: one that came back without a
            # result is not "the same step again" for the next group's call.
            first, second = ({"tool": "run_agent", "params": {"role": "implement", "capabilities": ["unit-a", "unit-b"], "passages": name}}
                             for name in ("passages-1", "passages-3"))
            self.assertEqual({key: (first["params"][key], second["params"][key]) for key in ("role", "capabilities")},
                             {"role": ("implement", "implement"), "capabilities": (["unit-a", "unit-b"], ["unit-a", "unit-b"])})

    def test_a_unit_none_of_whose_files_is_in_the_first_candidate_gets_no_author(self):
        job = Job(need=("render.sh", "a.c", "c.c"))  # the renders never read b.c
        self.assertEqual(self.play(job), strategies.DONE)
        group = next(line for line in job.history if line["tool"] == "run_parallel_agents")
        self.assertEqual(group["params"]["requests"], [{"role": "implement", "capabilities": [unit]} for unit in ("unit-a", "unit-c")])
        self.assertNotIn("b.c", self.delivered())

    def test_every_declared_command_is_compared_on_the_first_candidate_before_any_author_is_called(self):
        # The need set misses a file that only a delivered command reads (a trace can miss one): the quick
        # command renders, the delivered one does not, and the first candidate is laid out whole.
        job = Job(full_reads=("docs.md",), layers=[["unit-driver"]])
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools()[3:11], ["start_from_original", "compare_product:probe", "compare_product:full",
                                              "start_from_original",  # wide: no file more
                                              "start_from_original", "compare_product:probe", "compare_product:full",
                                              "run_agent:implement"])
        self.assertEqual((self.delivered()["docs.md"], self.reduced()), ("unused", ["unit-driver"]))
        # No author is called before both comparisons of a first candidate found its product identical.
        first_call = next(index for index, name in enumerate(self.tools()) if name.startswith("run_agent"))
        self.assertEqual(self.tools()[first_call - 2:first_call], ["compare_product:probe", "compare_product:full"])

    def test_a_product_without_a_quick_command_is_compared_at_the_delivered_size_at_every_step(self):
        job = Job(probe=False, authors={"unit-b": wrong}, repairs={"unit-b": [nothing, fixed]})
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertNotIn("compare_product:probe", self.tools())
        self.assertEqual(self.tools()[3:5], ["start_from_original", "compare_product:full"])
        # The last layer's comparison was a full one of what is delivered: none follows it.
        self.assertEqual(self.tools()[-2:], ["compare_product:full", "deliver"])
        # The first candidate, the first layer, the second layer, three units one at a time and the repaired one.
        self.assertEqual(self.tools().count("compare_product:full"), 7)
        self.assertEqual(self.reduced(), ["unit-driver", "unit-a", "unit-b", "unit-c"])

    def test_an_original_that_does_not_render_its_own_product_ends_the_job(self):
        job = Job(layers=[["unit-driver"]])
        job.renders = lambda files, tier: False
        stop = self.play(job)
        self.assertIsInstance(stop, strategies.Stop)
        self.assertIsInstance(stop.error, execution.BaselineUnusable)
        self.assertIn("with every tracked file of its commit", str(stop.error))
        self.assertIn("no fault of a candidate", str(stop.error))
        self.assertEqual(self.tools()[3:], ["start_from_original", "compare_product:probe", "start_from_original",
                                            "start_from_original", "compare_product:probe"])
        self.assertEqual(self.levels(), [("narrow", "done"), ("wide", "unchanged"), ("all", "done")])
        self.assertIsNone(job.delivered)
        # The same where only a delivered command differs, with every tracked file too.
        job = Job(layers=[["unit-driver"]])
        job.renders = lambda files, tier: tier == "probe"
        stop = self.play(job)
        self.assertIsInstance(stop.error, execution.BaselineUnusable)
        self.assertEqual(self.tools()[3:], ["start_from_original", "compare_product:probe", "compare_product:full",
                                            "start_from_original", "start_from_original", "compare_product:probe",
                                            "compare_product:full"])
        self.assertNotIn("run_agent:implement", self.tools())

    def test_a_reference_that_could_not_be_captured_ends_the_job_before_the_seal(self):
        stop = self.play(Job(reference="failed"))
        self.assertIsInstance(stop.error, execution.BaselineUnusable)
        self.assertIn("the film was not made", str(stop.error))
        self.assertEqual(self.tools(), ["create_workspace", "capture_product_reference"])
        # Where the capture says that every problem is the machine's, nothing is said of the original: the job
        # ends with that, and not as one whose original gives no reference.
        job = Job(reference="failed")
        job.capture_product_reference = lambda: {"outcome": "failed", "problems": ["sandbox_missing"], "again": True}
        stop = self.play(job)
        self.assertNotIsInstance(stop.error, execution.CheckpointInvalid)
        self.assertIn("for reasons that are the machine's and not the original's (sandbox_missing)", str(stop.error))
        self.assertIn("Start the job again", str(stop.error))
        job.capture_product_reference = lambda: {"outcome": "failed", "problems": ["render_failed"], "again": False}
        self.assertIsInstance(self.play(Job(reference="failed")).error, execution.BaselineUnusable)

    def test_a_reference_that_is_no_longer_the_sealed_one_ends_the_job_at_the_comparison_s_refusal(self):
        import inspect
        from nanolize.job_tools import product as reference
        self.assertIn(product.UNSEALED, inspect.getsource(reference.compare))  # the words are the tool's own
        refused = product.UNSEALED + ", so nothing is compared with it: A record of the product's reference is not the one the checkpoint sealed: product/reference/film/1.json"
        job = Job(layers=[["unit-driver"]])
        self.until(job, "compare_product", 3)  # after the author's change
        real = job.compare_product
        job.compare_product = lambda tier, hidden=True: {"outcome": "blocked", "reason": refused}
        stop = self.play(job)
        self.assertIsInstance(stop.error, execution.ProductReferenceChanged)
        self.assertEqual((str(stop.error), stop.error.public_reason), (refused, refused))
        # One refused call: it is no step to take again, and no wait.
        self.assertEqual([line["status"] for line in job.history[-2:]], ["ok", "blocked"])
        self.assertNotIsInstance(stop.error, execution.ProductPaused)
        # A comparison refused for anything else is a refused step like any other: counted, then the job waits.
        job = Job(layers=[["unit-driver"]])
        self.until(job, "compare_product", 3)
        job.compare_product = lambda tier, hidden=True: {"outcome": "blocked", "reason": "The product has no reference to compare with"}
        self.paused(self.play(job), "refused where it stands (2 times in a row)")
        self.assertTrue(callable(real))

    def test_the_parts_of_a_unit_that_was_split_are_units_of_one_layer(self):
        # A unit over the order's limit is cut into parts (product_manifest: <id>-<directory>, <id>-part<n>, each
        # with part_of): each part is a capability of the plan that owns files, so each has its own author call,
        # the parts that were cut by files have no edge among them, and what depended on the unit depends on all.
        plan = {"selection": {"kept": ["product", "shared", "big-src", "big-part1", "big-part2", "driver"]},
                "capabilities": [{"id": "product"}, {"id": "shared", "files": ["src/common.h"]},
                                 {"id": "big-src", "files": ["src/a.c"]}, {"id": "big-part1", "files": ["lib/x.c"]},
                                 {"id": "big-part2", "files": ["lib/y.c"]}, {"id": "driver", "files": ["render.sh"]}],
                "manifest": {"capabilities": [
                    {"id": "product"}, {"id": "shared"}, {"id": "big-src", "depends_on": ["shared"], "part_of": "big"},
                    {"id": "big-part1", "depends_on": ["shared"], "part_of": "big"},
                    {"id": "big-part2", "depends_on": ["shared"], "part_of": "big"},
                    {"id": "driver", "depends_on": ["big-src", "big-part1", "big-part2"]}]}}
        with patch.object(product, "_plan", lambda state: plan):
            self.assertEqual(product.units(None), [["shared"], ["big-src", "big-part1", "big-part2"], ["driver"]])
            # What merged copies tied is an edge like a declared one; a unit that owns no file ties nothing.
            self.assertEqual(product.units(None, [("big-part1", "big-src"), ("big-part2", "product"), ("big-src", "shared")]),
                             [["shared"], ["big-src", "big-part2"], ["big-part1"], ["driver"]])
            self.assertEqual(product.unit_files(None, "big-part2"), {"lib/y.c"})
        from nanolize import product_drafts
        self.assertEqual(product_drafts.unit_files(plan, "big-part1", ["big-part1"]), {"lib/x.c"})  # what a revert of the unit puts back

    def test_where_no_author_call_can_start_what_is_reduced_so_far_is_delivered(self):
        job = Job(calls=1)  # the owner's limit leaves one author call
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools()[6:], ["run_agent:implement", "save_candidate", "compare_product:probe",
                                            "compare_product:full", "deliver"])
        self.assertEqual(self.reduced(), ["unit-driver"])
        # And a unit that alters the product is put back without a repair that cannot be paid.
        job = Job(calls=1, authors={"unit-driver": wrong}, repairs={"unit-driver": [fixed]})
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.reduced(), [])
        self.assertNotIn("run_agent:repair", self.tools())

    def test_a_hand_in_that_is_refused_leaves_its_unit_as_it_was(self):
        refused = lambda files, unit: {**files, **{name: "REFUSED" for name in UNITS[unit]}}
        job = Job(authors={"unit-driver": refused, "unit-b": refused})
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.reduced(), ["unit-a", "unit-c"])
        self.assertEqual(self.tools().count("run_agent:implement"), 1)  # nobody is asked a second time

    def test_authors_that_change_nothing_cost_no_render(self):
        job = Job(authors={unit: nothing for unit in UNITS})
        self.assertEqual(self.play(job), strategies.DONE)
        # ... nor at the end: what is delivered holds the first candidate's files, whose comparisons stand.
        self.assertEqual(self.tools(), [*ORDER, *START, "run_agent:implement", "save_candidate", "run_parallel_agents",
                                        "deliver"])

    def test_a_comparison_that_gives_no_verdict_is_taken_again_and_three_end_the_job(self):
        job = Job(layers=[["unit-driver"]], no_verdict=2)
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools()[4:8], ["compare_product:probe"] * 3 + ["compare_product:full"])
        job = Job(layers=[["unit-driver"]], no_verdict=3)
        stop = self.play(job)
        self.assertIsInstance(stop, strategies.Stop)
        self.assertIsInstance(stop.error, execution.ProductPaused)  # the job waits: no failure, nothing lost
        self.assertIn("could not be compared: 3 comparisons in this session said nothing", str(stop.error))
        self.assertIn("Resume the job", str(stop.error))
        self.assertEqual(self.tools()[4:], ["compare_product:probe"] * 3)
        self.assertEqual(str(product.next_step(job.state()).error), str(stop.error))  # in the same session the stop stands
        # A new session counts anew: the comparison is taken again, and the job goes on to its delivery.
        job.resume()
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools()[4:9], ["compare_product:probe"] * 4 + ["compare_product:full"])
        self.assertEqual(self.reduced(), ["unit-driver"])

    def test_a_step_that_is_refused_twice_where_it_stands_ends_the_job(self):
        job = Job(layers=[["unit-driver"]], refuse={"deliver"})
        stop = self.play(job)
        self.assertIsInstance(stop, strategies.Stop)
        self.assertIsInstance(stop.error, execution.ProductPaused)
        self.assertIn("The step deliver of the product job is refused where it stands (2 times in a row): refused by the test",
                      str(stop.error))
        self.assertEqual([line["status"] for line in job.history[-2:]], ["blocked", "blocked"])
        # In a new session the step is taken again: what refused it may be gone.
        job.resume()
        job.refuse = set()
        self.assertEqual(self.play(job), strategies.DONE)

    def test_every_state_has_one_next_step_whoever_asks(self):
        for authors, repairs in (({}, {}), ({"unit-b": wrong}, {"unit-b": [nothing, fixed]}),
                                 ({"unit-a": large_only, "unit-c": wrong}, {"unit-c": [nothing, nothing]})):
            with self.subTest(authors=sorted(authors)):
                straight = Job(authors=authors, repairs=repairs)
                self.assertEqual(self.play(straight), strategies.DONE)
                expected, files = self.tools(), self.delivered()
                resumed = Job(authors=authors, repairs=repairs)
                self.assertEqual(self.play(resumed, resume_each=True), strategies.DONE)
                self.assertEqual((self.tools(), self.delivered()), (expected, files))
        # A delivered job has no step, in any session.
        self.assertEqual(product.next_step(resumed.state()), strategies.DONE)
        self.assertEqual(product.peek(resumed.state()), strategies.DONE)

    def test_steps_a_host_took_by_hand_are_passed_over(self):
        job = Job(layers=[["unit-driver"]])
        with patch.object(freeze, "order", lambda config: ORDER):
            for _ in range(6):
                job.run(product.next_step(job.state()))
        extra = strategies.Step("measure_code", {}, caller="owner")
        job.at = job.current
        job.measure_code = lambda: {"outcome": "measured"}
        job.record(extra, {"outcome": "measured"})
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools()[6:], ["measure_code", "run_agent:implement", "save_candidate",
                                            "compare_product:probe", "compare_product:full", "deliver"])

    # ---- what a second reader found (review rewrite2), rule by rule

    def paused(self, stop, words):
        self.assertIsInstance(stop, strategies.Stop)
        self.assertIsInstance(stop.error, execution.ProductPaused)
        self.assertIn(words, str(stop.error))
        self.assertIn(product.KEPT, str(stop.error))

    def until(self, job, tool, count=1):
        """Drive ``job`` up to (not with) the ``count``-th time the order chooses ``tool``; returns that step."""
        for item in (patch.object(product, "units", lambda state, ties=(): job.layered(ties)), patch.object(product, "changes", job.changes),
                     patch.object(product, "files_of", job.files_of),
                     patch.object(product, "unit_files", lambda state, unit: set(UNITS[unit])),
                     patch.object(product, "_authorable", lambda state, role: job.calls is None or job.calls > 0),
                     patch.object(product, "_evidence", lambda state, tier: job.evidence(tier)),
                     patch.object(product, "_left", lambda state: job.left), patch.object(product, "orphans", job.orphans),
                     patch.object(freeze, "order", lambda config: ORDER)):
            item.start()
            self.addCleanup(item.stop)
        self.job = job
        for _ in range(200):
            step = product.next_step(job.state())
            self.assertIsInstance(step, strategies.Step, step)
            if step.tool == tool:
                count -= 1
                if not count:
                    return step
            job.run(step)
        self.fail("never chose " + tool)

    def test_one_comparison_without_a_verdict_in_each_of_many_sessions_never_stops_the_job(self):
        job = Job(layers=[["unit-driver"]], no_verdict=5)
        self.until(job, "compare_product")
        for _ in range(5):  # each session takes one comparison that says nothing, and its worker ends
            job.run(product.next_step(job.state()))
            job.resume()
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.reduced(), ["unit-driver"])

    def test_a_render_that_failed_for_the_machine_s_reasons_is_no_verdict_on_the_candidate(self):
        for reason in product.MACHINE:
            with self.subTest(reason=reason):
                away = {"outcome": "different", "commands": [{"id": "film-small", "status": "failed", "reason": reason}]}
                self.assertEqual(product.verdict(away), "machine")
                # After the layer's author: the comparison fails twice for the machine's reason and is taken again;
                # the unit is not repaired and not put back.
                job = Job(layers=[["unit-driver"]])
                self.until(job, "compare_product", 3)
                job.machine = [away, away]
                self.assertEqual(self.play(job), strategies.DONE)
                self.assertEqual(self.tools()[6:], ["run_agent:implement", "save_candidate", *["compare_product:probe"] * 3,
                                                    "compare_product:full", "deliver"])
                self.assertEqual(self.reduced(), ["unit-driver"])
        # On the first candidate it climbs no ladder and ends no job: three in a session let the job wait.
        job = Job(layers=[["unit-driver"]], machine=[{"outcome": "different", "commands": [
            {"id": "film-small", "status": "failed", "reason": "sandbox_missing"}]}] * 3)
        self.paused(self.play(job), "could not be compared: 3 comparisons in this session said nothing of the candidate "
                                    "(sandbox_missing)")
        self.assertEqual(self.levels(), [("narrow", "done")])
        # What is the candidate's stays the candidate's: a render that did not start, a build that failed.
        for found in ({"outcome": "different", "commands": [{"id": "film", "status": "failed", "reason": "not_started"}]},
                      {"outcome": "not_built"}, {"outcome": "different"},
                      {"outcome": "different", "commands": [{"id": "a", "status": "failed", "reason": "node_unavailable"},
                                                            {"id": "b", "status": "different"}]}):
            self.assertEqual(product.verdict(found), "candidate", found)
        self.assertEqual([product.verdict({"outcome": name}) for name in ("identical", "within_tolerance", "not_compared")],
                         ["good", "good", "machine"])

    def test_within_tolerance_renders_the_product_and_not_built_does_not(self):
        job = Job(outcomes=("within_tolerance", "not_built"), authors={"unit-b": wrong}, repairs={"unit-b": [nothing, nothing]})
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.reduced(), ["unit-driver", "unit-a", "unit-c"])  # kept on within_tolerance, put back on not_built
        self.assertEqual(self.tools().count("run_agent:repair"), 2)

    def test_a_candidate_of_the_same_files_made_by_hand_changes_nothing_of_the_order(self):
        straight = Job()
        self.assertEqual(self.play(straight), strategies.DONE)
        expected, files = [name for name in self.tools()], self.delivered()
        # Between two layers, and before the comparison at the delivered size: a restore makes a new name for the
        # files the job holds. No group of authors and no comparison is asked a second time.
        for tool, count in (("run_parallel_agents", 1), ("compare_product", 5), ("deliver", 1)):
            with self.subTest(before=tool):
                job = Job()
                self.until(job, tool, count)
                job.by_hand("restore_candidate", candidate_id=job.current, reason="by hand")
                self.assertEqual(self.play(job), strategies.DONE)
                self.assertEqual([name for name in self.tools() if name != "restore_candidate"], expected)
                self.assertEqual(self.delivered(), files)

    def test_a_candidate_of_other_files_made_by_hand_is_brought_back_before_the_order_goes_on(self):
        # The order has compared what it would deliver at the delivered size. By hand the job is put back to the
        # layer whose unit alters the product, and that is compared (different). The order delivers what IT
        # compared: it brings the job back first, and never asks for a delivery of what the job happens to hold.
        job = Job(authors={"unit-b": wrong}, repairs={"unit-b": [nothing, nothing]})
        self.until(job, "deliver")
        good, layer = job.current, next(line["result"]["candidate_id"] for line in job.history if line["tool"] == "run_parallel_agents")
        job.by_hand("revert_product_changes", reason="by hand", files=["b.c"], candidate_id=layer)
        job.by_hand("compare_product", tier="full")
        self.assertEqual(job.history[-1]["result"]["outcome"], "different")
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools()[-2:], ["revert_product_changes", "deliver"])
        self.assertEqual((job.history[-2]["caller"], job.history[-2]["params"]["candidate_id"]), ("strategy:product", good))
        self.assertEqual(self.delivered(), job.candidates[good])
        self.assertEqual(job.history[-1]["result"]["outcome"], "succeeded")
        # Without the comparison by hand the same: the delivery is of the files the order compared.
        job = Job(authors={"unit-b": wrong}, repairs={"unit-b": [nothing, nothing]})
        self.until(job, "deliver")
        good = job.current
        job.by_hand("revert_product_changes", reason="by hand", files=["b.c"], candidate_id=layer)
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.delivered(), job.candidates[good])
        self.assertNotIn("delivered_with_failures", [line["outcome"] for line in job.history])
        # And where what the job was put to by hand renders the product too (the first candidate's files, compared
        # at every tier): the order still delivers the candidate it went on from, with its reductions.
        job = Job(layers=[["unit-driver"]])
        self.until(job, "deliver")
        good = job.current
        job.by_hand("revert_product_changes", reason="by hand", files=["render.sh"], candidate_id="candidate-1")
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual((self.delivered(), self.reduced()), (job.candidates[good], ["unit-driver"]))

    def test_a_delivery_is_asked_with_the_requirement_that_it_succeeds(self):
        job = Job(layers=[["unit-driver"]])
        step = self.until(job, "deliver")
        self.assertEqual(step.params["require"], "succeeded")

    def test_a_journal_line_lost_after_a_revert_is_not_asked_for_again_and_the_job_ends(self):
        # A worker dies after the revert that puts unit-b back sealed its candidate and before its journal line.
        job = Job(authors={"unit-b": wrong}, repairs={"unit-b": [nothing, nothing]})
        self.until(job, "revert_product_changes", 4)
        job.run(product.next_step(job.state()))
        lost = job.lose_line()
        self.assertEqual((lost["tool"], lost["params"]["unit"]), ("revert_product_changes", "unit-b"))
        job.resume()
        self.assertEqual(self.play(job), strategies.DONE)
        # The new session reads what the job holds: no second revert of unit-b, each comparison once.
        after = self.tools()[self.tools().index("run_agent:repair"):]
        self.assertEqual(after, ["run_agent:repair", "save_candidate", "run_agent:repair", "save_candidate",
                                 "revert_product_changes", "compare_product:probe", "compare_product:full", "deliver"])
        self.assertEqual(self.reduced(), ["unit-driver", "unit-a", "unit-c"])
        # The line of the FIRST revert of that layer is lost (back to what rendered the product). Its candidate is
        # that step's result and no other's: the later reverts, of each unit's own files, are asked as always.
        job = Job(authors={"unit-b": wrong}, repairs={"unit-b": [nothing, nothing]})
        self.until(job, "revert_product_changes", 1)
        job.run(product.next_step(job.state()))
        self.assertIsNone(job.lose_line()["params"].get("unit"))
        job.resume()
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.reduced(), ["unit-driver", "unit-a", "unit-c"])
        self.assertEqual([line["params"].get("unit") for line in job.history if line["tool"] == "revert_product_changes"],
                         ["unit-a", "unit-b", "unit-b", "unit-c"])

    def test_a_journal_line_lost_after_the_first_candidate_is_not_asked_for_again(self):
        job = Job(layers=[["unit-driver"]])
        self.until(job, "compare_product")
        self.assertEqual(job.lose_line()["tool"], "start_from_original")
        job.resume()
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertNotIn("start_from_original", self.tools())  # the candidate the lost line made is the first candidate
        self.assertEqual(self.reduced(), ["unit-driver"])

    def test_a_journal_line_lost_after_a_save_leaves_the_unit_s_change_to_be_compared(self):
        job = Job(layers=[["unit-driver"]], authors={"unit-driver": wrong}, repairs={"unit-driver": [nothing, nothing]})
        self.until(job, "save_candidate")
        job.drafts_again = dict(job.drafts)
        job.run(product.next_step(job.state()))
        job.lose_line()
        job.drafts = job.drafts_again  # the drafts are in the workspace still; the new session saves them again
        job.resume()
        self.assertEqual(self.play(job), strategies.DONE)
        saved = next(line for line in job.history if line["tool"] == "save_candidate")
        self.assertIs(saved["result"]["unchanged"], True)  # the same files as the candidate the lost line made
        # The change is the unit's all the same: it is compared, found to alter the product, and put back.
        self.assertEqual(self.tools()[6:10], ["run_agent:implement", "save_candidate", "compare_product:probe", "run_agent:repair"])
        self.assertEqual(self.reduced(), [])

    def test_a_session_elsewhere_compares_again_what_its_delivery_cannot_read(self):
        job = Job(layers=[["unit-driver"]])
        self.until(job, "deliver")
        job.resume(place="node-b")  # the comparisons on record were made in another place: no evidence here
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools()[-4:], ["compare_product:full", "compare_product:probe", "compare_product:full", "deliver"])
        self.assertEqual(job.history[-1]["result"]["outcome"], "succeeded")

    def test_where_the_delivery_s_comparison_differs_the_candidate_that_renders_there_is_delivered(self):
        # A session elsewhere, where only the original's own files render the product: the comparison the delivery
        # reads is made there, differs for what was reduced, and the first candidate is compared and delivered.
        job = Job(layers=[["unit-driver"]], repairs={"unit-driver": [nothing, nothing]})
        self.until(job, "deliver")
        before = len(self.tools())
        job.resume(place="node-b")
        job.renders = lambda files, tier: files == job.candidates["candidate-1"]
        self.assertEqual(self.play(job), strategies.DONE)
        # The comparison there is a verdict on the files like any other: the unit's change alters the product where
        # the job runs now, its author is asked, and it is put back; the first candidate's files are compared there.
        self.assertEqual(self.tools()[before:], ["compare_product:probe", "run_agent:repair", "save_candidate", "run_agent:repair",
                                                 "save_candidate", "revert_product_changes", "compare_product:probe",
                                                 "compare_product:full", "deliver"])
        self.assertEqual((self.reduced(), job.history[-1]["result"]["outcome"]), ([], "succeeded"))
        # And where not even the original's own files render there, the job ends in the sentence that says so:
        # nothing is delivered with a failure.
        job = Job(layers=[["unit-driver"]], repairs={"unit-driver": [nothing, nothing]})
        self.until(job, "deliver")
        job.resume(place="node-b")
        job.renders = lambda files, tier: False
        stop = self.play(job)
        self.assertIsInstance(stop.error, execution.BaselineUnusable)
        self.assertIn("the place the candidate is rendered in is not the place the reference was", str(stop.error))
        self.assertIsNone(job.delivered)

    def test_a_difference_that_only_the_delivery_reads_is_compared_before_anything_is_delivered(self):
        # By hand one command is compared by itself and differs (the model: a comparison in the journal that names
        # no tier). The order's own comparisons do not hold it; the delivery would read it. The order takes the
        # tier's comparison again in a new session and delivers on what that finds.
        job = Job(layers=[["unit-driver"]])
        self.until(job, "deliver")
        chosen = {"outcome": "different", "tier": "full"}
        job.evidence = lambda tier, real=job.evidence: chosen if tier == "full" and chosen in [line["result"] for line in job.history[-1:]] else real(tier)
        job.at = job.current
        job.record(strategies.Step("compare_product", {"tier": "full", "commands": ["film"]}, caller="owner"), chosen)
        self.paused(self.play(job), "would take the step compare_product again")  # this session compared these files
        job.resume()
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools()[-2:], ["compare_product:full", "deliver"])
        self.assertEqual(self.reduced(), ["unit-driver"])

    def test_the_newest_candidate_of_which_every_tier_is_on_record_is_the_one_to_fall_back_to(self):
        job = Job(layers=[["unit-driver"]])
        self.until(job, "run_agent")
        self.assertEqual(product._best(job.state(), "candidate-1"), "candidate-1")  # the first, compared at every tier
        self.until(job, "compare_product", 1)  # the reduced unit, not yet compared
        self.assertEqual(product._best(job.state(), "candidate-1"), "candidate-1")
        self.until(job, "deliver")  # compared by the quick command and by the delivered ones
        self.assertEqual(product._best(job.state(), "candidate-1"), job.current)
        self.assertNotEqual(job.current, "candidate-1")
        # A candidate of which only the delivered commands' comparison found the product is not it.
        job = Job(layers=[["unit-driver"]], authors={"unit-driver": wrong})
        self.until(job, "run_agent", 2)
        job.renders = lambda files, tier: tier == "full"
        job.by_hand("compare_product", tier="full")
        self.assertEqual(product._best(job.state(), "candidate-1"), "candidate-1")

    def test_no_step_is_taken_twice_in_a_session_while_nothing_changed(self):
        job = Job(authors={"unit-b": wrong}, repairs={"unit-b": [nothing, nothing]})
        self.assertEqual(self.play(job), strategies.DONE)
        step = lambda tool, **params: strategies.Step(tool, params, caller=product.CALLER)
        again = lambda found: product._again(job.state(), found)
        group = [{"role": "implement", "capabilities": [unit]} for unit in LAYERS[1]]
        self.assertIn("would take the step run_parallel_agents again", again(step("run_parallel_agents", group="split", requests=group)))
        self.assertIsNone(again(step("run_parallel_agents", group="split", requests=group[:2])))
        self.assertIn("run_agent again", again(step("run_agent", role="implement", capabilities=["unit-driver"])))
        self.assertIsNone(again(step("run_agent", role="implement", capabilities=["unit-a"])))
        self.assertIn("run_agent again", again(step("run_agent", role="repair", capabilities=["unit-b"])))  # two were made
        self.assertIsNone(again(step("run_agent", role="repair", capabilities=["unit-c"])))
        # A comparison of the files the job holds gave its verdict in this session; a revert that the job's files
        # already show is not made again; a save and a delivery have no such bound.
        self.assertIn("compare_product again", again(step("compare_product", tier="full")))
        last = next(line for line in reversed(job.history) if line["tool"] == "revert_product_changes")
        self.assertIsNone(again(step("revert_product_changes", **{key: last["params"][key] for key in ("files", "candidate_id", "unit")})))
        job.at = job.current
        job.record(step("revert_product_changes", files=["a.c"], candidate_id="candidate-1"), {"outcome": "unchanged", "files": []})
        self.assertIn("revert_product_changes again", again(step("revert_product_changes", files=["a.c"], candidate_id="candidate-1")))
        self.assertIsNone(again(step("save_candidate", reason="r", restore_drafts=True)))
        self.assertIsNone(again(step("deliver", reason="r", require="succeeded")))
        # A new session has taken nothing yet.
        job.resume()
        self.assertIsNone(product._again(job.state(), step("compare_product", tier="full")))

    def test_the_delivery_s_evidence_is_each_command_s_newest_row_with_the_hidden_values_a_full_comparison_held(self):
        from nanolize.job_tools import acceptance
        state = types.SimpleNamespace(config={"product": {"kind": "video", "commands": [
            {"id": "film-small", "tier": "probe"}, {"id": "film", "tier": "full"}, {"id": "titles", "tier": "full"}]}})
        row = lambda name, tier, status, **more: {"id": name, "tier": tier, "status": status, **more}

        def read(*observations):
            with patch.object(acceptance, "product_observations", return_value=[(None, {"commands": rows}) for rows in observations]):
                return [None if found is None else product.verdict(found)
                        for found in (product._evidence(state, "probe"), product._evidence(state, "full"))]
        self.assertEqual(read(), [None, None])
        self.assertEqual(read([row("film-small", "probe", "identical")]), ["good", None])
        # Every command of the tier must have a row: one of two is no evidence of the tier.
        self.assertEqual(read([row("film", "full", "identical")]), [None, None])
        both = [row("film", "full", "identical"), row("titles", "full", "within_tolerance")]
        self.assertEqual(read(both), [None, "good"])
        # The newest row of a command is what the delivery reads, whichever comparison held it.
        self.assertEqual(read(both, [row("titles", "full", "different")]), [None, "candidate"])
        self.assertEqual(read([row("titles", "full", "different")], both), [None, "good"])
        # A hidden value that a comparison of the delivered commands held decides with them.
        self.assertEqual(read(both + [row("hidden-1", "hidden", "identical")]), [None, "good"])
        self.assertEqual(read(both + [row("hidden-1", "hidden", "different")]), [None, "candidate"])
        self.assertEqual(read(both + [row("hidden-1", "hidden", "not_compared", reason="space_changed")]), [None, "machine"])
        self.assertEqual(read([row("film-small", "probe", "identical"), row("hidden-1", "hidden", "different")]), ["good", None])
        # A job that compares by the pictures its encoder reads: within the bounds is the product, as within the
        # original's own tolerance is, and one command that is not decides as in any job.
        self.assertEqual(read([row("film-small", "probe", "within_bounds")]), ["good", None])
        self.assertEqual(read([row("film", "full", "within_bounds"), row("titles", "full", "identical")]), [None, "good"])
        self.assertEqual(read([row("film", "full", "within_bounds"), row("titles", "full", "within_bounds")]), [None, "good"])
        self.assertEqual(read([row("film", "full", "within_bounds"), row("titles", "full", "different")]), [None, "candidate"])

    # ---- the render that counts what the original runs: a hint, and nothing the order depends on

    def test_what_the_original_runs_is_counted_once_before_the_first_author_call_and_never_holds_the_job(self):
        for outcome in ("done", "none"):
            with self.subTest(outcome=outcome):
                job = Job(layers=[["unit-driver"]], coverage=outcome)
                self.assertEqual(self.play(job), strategies.DONE)
                self.assertEqual(self.tools(), [*ORDER, *START, "collect_product_coverage", "run_agent:implement",
                                                "save_candidate", "compare_product:probe", "compare_product:full", "deliver"])
                self.assertEqual(job.history[6]["params"], {})
        # A job with nothing to count is asked all the same (the step itself says so), once.
        job = Job(layers=[["unit-driver"]])
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual([line["result"]["outcome"] for line in job.history if line["tool"] == product.COVERAGE], ["skipped"])
        # A refusal of the step is "no hint": asked once, never a second time, and the job goes on to its delivery.
        job = Job(layers=[["unit-driver"]], coverage="done", refuse={"collect_product_coverage"})
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual([line["status"] for line in job.history if line["tool"] == product.COVERAGE], ["blocked"])
        self.assertEqual(self.reduced(), ["unit-driver"])
        # Where the time does not hold the step beside what the order owes: it renders nothing (it is asked to, and
        # says so: tests/test_product_order_ends.py). The step renders the
        # delivered command within a limit of its own (here the limits a command has unless it names one, with
        # its export and the reading: 1,500 s), and after it the order owes the quick comparison and the
        # delivered one (10 s and 100 s, with the margin: 137.5 s). The first two comparisons took 110 s.
        for left, rendered in ((110 + 120, False), (110 + 1500 + 137, False), (110 + 1500 + 138, True)):
            job = Job(layers=[["unit-driver"]], coverage="done", left=left)
            self.assertEqual(self.play(job), strategies.DONE)
            self.assertEqual("collect_product_coverage" in self.tools(), rendered, left)
        # And once an author was called it comes too late: a job that goes on from there does not ask for it,
        # and takes the call that is on record.
        job = Job(layers=[["unit-driver"]], coverage="done")
        self.until(job, "collect_product_coverage")
        job.by_hand("run_agent", role="implement", capabilities=["unit-driver"])
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools()[6:], ["run_agent:implement", "save_candidate", "compare_product:probe",
                                            "compare_product:full", "deliver"])
        # Nor are the copies merged then, nor the repeated passages looked for.
        self.assertFalse({"merge_identical_files", "find_repeated_passages"} & {line["tool"] for line in job.history})
        # A new session after the step finds the same next step: it is not asked again.
        job = Job(layers=[["unit-driver"]], coverage="done")
        self.until(job, "run_agent")
        job.resume()
        self.assertEqual(product.next_step(job.state()).tool, "run_agent")

    # ---- the hidden values of a product's space

    def test_the_layers_of_a_product_without_a_quick_command_are_compared_without_the_hidden_values(self):
        def other_values(files, unit):  # a change that alters only what other values of the range render
            return {**files, **{name: files[name] + " OTHER VALUES" for name in UNITS[unit]}}
        job = Job(probe=False, space=True, authors={"unit-b": other_values})
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools(), [
            *ORDER, "start_from_original", "compare_product:full",                # the first candidate: with the hidden values
            "run_agent:implement", "save_candidate", "compare_product:full:declared",
            "run_parallel_agents", "compare_product:full:declared",               # each layer: the declared commands alone
            "compare_product:full",                                               # what would be delivered: with the hidden values
            "revert_product_changes",                                             # they differ: the units one at a time, with them
            "revert_product_changes", "compare_product:full",
            "revert_product_changes", "compare_product:full",
            "revert_product_changes", "compare_product:full", "revert_product_changes",
            "revert_product_changes", "compare_product:full",
            "deliver"])
        self.assertEqual(self.reduced(), ["unit-driver", "unit-a", "unit-c"])  # the unit that alters other values is put back
        self.assertEqual([line["params"] for line in job.history if line["tool"] == "compare_product"][2], {"tier": "full", "hidden": False})
        # A product with a quick command, or without a space, asks as it always did: the parameter is in no step.
        for options in ({"space": True}, {"probe": False}):
            with self.subTest(**options):
                job = Job(layers=[["unit-driver"]], **options)
                self.assertEqual(self.play(job), strategies.DONE)
                self.assertNotIn("hidden", {key for line in job.history for key in line["params"]})
        self.assertEqual([product.working(Job(**options).state()) for options in ({}, {"space": True}, {"probe": False},
                                                                               {"probe": False, "space": True})],
                         ["probe", "probe", "full", product.DECLARED])

    def test_a_comparison_with_the_hidden_values_that_found_the_product_stands_for_one_without_them(self):
        # Authors that change nothing: the layer's candidate holds the first candidate's files, which rendered every
        # command and every hidden value: nothing is compared for it, with or without them.
        job = Job(probe=False, space=True, authors={unit: nothing for unit in UNITS})
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools(), [*ORDER, "start_from_original", "compare_product:full", "run_agent:implement",
                                        "save_candidate", "run_parallel_agents", "deliver"])
        # And a layer's candidate that somebody compared with the hidden values, which it rendered: the order asks no
        # comparison without them for the same files.
        job = Job(probe=False, space=True, layers=[["unit-driver"]])
        step = self.until(job, "compare_product", 2)
        self.assertEqual(step.params, {"tier": "full", "hidden": False})
        job.by_hand("compare_product", tier="full")
        job.resume()
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools()[4:], ["compare_product:full", "run_agent:implement", "save_candidate", "compare_product:full",
                                            "deliver"])
        # One with the hidden values that differs says nothing of the declared commands alone: that is asked.
        job = Job(probe=False, space=True, layers=[["unit-driver"]],
                  authors={"unit-driver": lambda files, unit: {**files, "render.sh": files["render.sh"] + " OTHER VALUES"}})
        self.until(job, "compare_product", 2)
        job.by_hand("compare_product", tier="full")
        self.assertEqual(job.history[-1]["result"]["outcome"], "different")
        job.resume()
        self.assertEqual(product.next_step(job.state()).params, {"tier": "full", "hidden": False})

    def test_hidden_values_whose_record_is_gone_end_the_job_in_words_of_their_own(self):
        gone = {"outcome": "not_compared", "commands": [
            {"id": "film", "tier": "full", "status": "identical"},
            {"id": "hidden-1", "tier": "hidden", "status": "not_compared", "reason": "space_changed"}]}
        job = Job(probe=False, space=True, layers=[["unit-driver"]], machine=[gone])
        stop = self.play(job)
        self.assertIsInstance(stop, strategies.Stop)
        self.assertIsInstance(stop.error, execution.ProductSpaceChanged)
        self.assertNotIsInstance(stop.error, execution.ProductPaused)  # no wait: a resume cannot bring the record back
        self.assertIn("can no longer be compared (space_changed)", str(stop.error))
        self.assertNotIn("esume", str(stop.error) + execution.ProductSpaceChanged.public_reason)
        self.assertIn("Start a new job", execution.ProductSpaceChanged.public_reason)
        self.assertEqual(self.tools()[4:], ["compare_product:full"])  # the comparison is not taken again
        job.resume()
        self.assertIsInstance(self.play(job).error, execution.ProductSpaceChanged)
        self.assertEqual(self.tools()[4:], ["compare_product:full"])

    def test_a_comparison_that_the_delivery_does_not_read_is_asked_once_a_session_and_then_the_job_waits(self):
        job = Job(layers=[["unit-driver"]])
        self.until(job, "deliver")
        job.evidence = lambda tier: None  # whatever is compared, the delivery reads none of it
        before = len(job.history)
        # This session compared these files already: the comparison is not asked a second time in it.
        self.paused(self.play(job), "would take the step compare_product again")
        self.assertEqual(len(job.history), before)
        for session in (1, 2):  # one more comparison a session, never a loop
            job.resume()
            self.paused(self.play(job), "would take the step compare_product again")
            self.assertEqual((len(job.history), self.tools()[-1]), (before + session, "compare_product:probe"))

    def test_a_refused_delivery_lets_the_job_wait_and_a_resume_takes_it_again(self):
        job = Job(layers=[["unit-driver"]], refuse={"deliver"})
        self.paused(self.play(job), "refused where it stands (2 times in a row)")
        self.assertEqual(self.tools()[-2:], ["deliver", "deliver"])
        self.assertTrue(product.COUNTS_BLOCKED)  # the worker leaves the count of refusals to the order (job_runner._advance)

    def test_the_clock_is_looked_at_before_a_comparison_is_asked(self):
        # Time for the layers' comparisons, and after the second layer for less than a quick comparison and the
        # delivered one after it: the order stops reducing, compares the last candidate that rendered the product at
        # the delivered size, and delivers it. (A probe takes 10, a full comparison 100.)
        job = Job(left=10 + 100 + 10 + 130)
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools()[6:], ["run_agent:implement", "save_candidate", "compare_product:probe",
                                            "run_parallel_agents",  # merged, and no time to compare it
                                            "revert_product_changes", "compare_product:full", "deliver"])
        self.assertEqual(self.reduced(), ["unit-driver"])
        # With less than one comparison of the delivered commands left: the newest candidate of which every tier is
        # on record, which is the first; nothing is compared.
        job = Job()
        self.until(job, "compare_product", 4)  # the comparison of the second layer's candidate is the next step
        job.left = 100  # (the authors took their time)
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools()[9:], ["run_parallel_agents", "revert_product_changes", "deliver"])
        self.assertEqual(self.reduced(), [])
        self.assertEqual(self.delivered(), {name: ORIGINAL[name] for name in ("render.sh", "a.c", "b.c", "c.c")})
        # The last candidate that rendered the quick command does not render the delivered ones: it is not delivered
        # on the strength of having been compared; the first candidate is.
        job = Job(left=10 + 100 + 10 + 130, authors={"unit-driver": large_only})
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools()[9:], ["run_parallel_agents", "revert_product_changes", "compare_product:full",
                                            "revert_product_changes", "deliver"])
        self.assertEqual(self.reduced(), [])
        # With all the time a job needs the clock changes nothing.
        job = Job(left=10 ** 6)
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.reduced(), ["unit-driver", "unit-a", "unit-b", "unit-c"])
        # And where not even the delivery's own comparison fits (a session elsewhere, no time): the job waits.
        job = Job(layers=[["unit-driver"]])
        self.until(job, "deliver")
        job.resume(place="node-b")
        job.left = 5
        self.paused(self.play(job), "The time left does not hold the comparison the delivery needs")

    def test_a_unit_s_change_is_taken_whole_at_the_delivered_size(self):
        # unit-b's first call alters the product; its repair takes the fault out and adds a file the unit's file
        # needs. unit-a's change shows only at the delivered size, so the units are taken one at a time there.
        def repaired(files, unit):
            return {**{name: text.replace(" WRONG", " smaller, with its helper") for name, text in files.items()}, "b_helper.h": "helper"}
        job = Job(authors={"unit-a": large_only, "unit-b": wrong}, repairs={"unit-b": [repaired]})
        self.assertEqual(self.play(job), strategies.DONE)
        delivered = self.delivered()
        self.assertEqual((delivered["b.c"], delivered.get("b_helper.h")), ("scene b smaller, with its helper", "helper"))
        self.assertEqual(delivered["a.c"], "scene a")  # unit-a is put back
        whole = next(line for line in job.history if line["tool"] == "revert_product_changes"
                     and line["params"].get("unit") == "unit-b" and "b_helper.h" in line["params"]["files"])
        self.assertEqual(whole["params"]["files"], ["b.c", "b_helper.h"])

    def test_a_comparison_counts_for_the_files_it_ran_on_and_for_no_others(self):
        # By hand, the layer that alters the product is compared once more and then put back to what rendered it.
        # The order's own comparison of unit-a alone finds no verdict in those lines: it is asked.
        job = Job(authors={"unit-b": wrong}, repairs={"unit-b": [nothing, nothing]})
        self.until(job, "revert_product_changes")
        job.by_hand("compare_product", tier="probe")  # of the merged layer: different
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.reduced(), ["unit-driver", "unit-a", "unit-c"])
        self.assertEqual(self.tools().count("compare_product:probe"), 2 + 2 + 3)

    def test_a_group_counts_for_the_files_it_started_from(self):
        # A group of the same requests that ran on other files (the first candidate's, by hand, after the first
        # layer was settled) is not the second layer's group: that one is asked on the first layer's candidate,
        # and what it merged holds the first layer's reduction.
        job = Job()
        self.until(job, "run_parallel_agents")  # the first layer is settled: the job holds the driver, reduced
        good = job.current
        requests = [{"role": "implement", "capabilities": [unit]} for unit in LAYERS[1]]
        job.by_hand("revert_product_changes", reason="by hand", files=["render.sh"], candidate_id="candidate-1")
        job.by_hand("run_parallel_agents", group="split", requests=requests, reason="by hand")
        job.by_hand("revert_product_changes", reason="by hand", files=["render.sh", "a.c", "b.c", "c.c"], candidate_id=good)
        # In the session that ran that group the order does not start the same authors a second time: the job waits.
        self.paused(self.play(job), "would take the step run_parallel_agents again")
        self.assertEqual(self.tools().count("run_parallel_agents"), 1)
        job.resume()
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools().count("run_parallel_agents"), 2)
        group = [line for line in job.history if line["tool"] == "run_parallel_agents"][-1]
        self.assertEqual((group["caller"], job.candidates[group["candidate"]]["render.sh"]), ("strategy:product", "driver smaller"))
        self.assertEqual(self.reduced(), ["unit-driver", "unit-a", "unit-b", "unit-c"])

    def test_the_one_unit_of_a_layer_gets_no_call_once_none_can_start_and_a_rejected_call_is_passed_over(self):
        job = Job(calls=0, layers=[["unit-driver"], ["unit-a"]])
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools(), [*ORDER, *START, "deliver"])
        job = Job(layers=[["unit-driver"], ["unit-a"]])
        job.run_agent = lambda role, capabilities: ({"outcome": "rejected", "role": role} if capabilities == ["unit-driver"]
                                                    else Job.run_agent(job, role, capabilities))
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools()[6:9], ["run_agent:implement", "run_agent:implement", "save_candidate"])  # no save of the first
        self.assertEqual(self.reduced(), ["unit-a"])

    def test_a_repair_whose_save_is_refused_is_no_candidate(self):
        refused = lambda files, unit: {**files, **{name: "REFUSED" for name in UNITS[unit]}}
        job = Job(layers=[["unit-driver"]], authors={"unit-driver": wrong}, repairs={"unit-driver": [refused, fixed]})
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools()[8:], ["compare_product:probe", "run_agent:repair", "save_candidate",
                                            "run_agent:repair", "save_candidate", "compare_product:probe",
                                            "compare_product:full", "deliver"])
        self.assertEqual(self.reduced(), ["unit-driver"])

    def test_the_order_begins_after_the_last_seal_and_a_first_candidate_that_was_not_laid_ends_the_job(self):
        # A first candidate, then a change of contract seals again: what was laid before is not this contract's.
        job = Job(layers=[["unit-driver"]])
        self.until(job, "run_agent")
        job.by_hand("seal_contract")
        job.current = None
        self.assertEqual(self.play(job), strategies.DONE)
        self.assertEqual(self.tools().count("start_from_original"), 2)
        job = Job(layers=[["unit-driver"]])
        job.start_from_original = lambda level: {"outcome": "rejected", "reason": "integration_rejected"}
        stop = self.play(job)
        self.assertIn("could not be laid out as the first candidate", str(stop.error))
        self.assertNotIsInstance(stop.error, execution.ProductPaused)

    def test_the_strategy_is_the_one_a_product_job_is_given(self):
        self.assertIs(strategies.load({"strategy": {"name": "product"}}), product)
        self.assertIsNot(strategies.load({"strategy": {"name": "controller"}}), product)
        self.assertIsNot(strategies.load({}), product)


class WaitTests(unittest.TestCase):
    """What the worker makes of the order's stops: a job that waits with everything kept, never a failed one."""

    def settle(self, error, checkpoint=True):
        """The job's public record after its worker stopped with ``error`` (a synthetic product job)."""
        directory = Path(self.enterContext(tempfile.TemporaryDirectory())) / "job"
        directory.mkdir()
        config = {"job_dir": str(directory), "execution_authorized": True, "launch_generation": "d" * 32,
                  "launch_owner": "e" * 32 + "-" + "d" * 32, "created_epoch": time.time(), "job_timeout": 60,
                  "owner_profile": "fixture-owner", "active_lock": str(directory.parent / "synthetic.lock"),
                  "strategy": {"name": "product"}}
        execution._save(directory / "config.json", config)
        if checkpoint:
            execution._save(directory / "checkpoint.json", {})  # a checkpoint to resume from
        execution._save(directory / "public.json", {"job_id": "e" * 32, "status": "running", "events": []})
        with patch.object(execution, "_pipeline", side_effect=error), \
                patch.object(execution, "terminate_owned_processes", return_value={"stopped": True}):
            self.assertEqual(execution._worker(directory / "config.json"), 1)
        return json.loads((directory / "public.json").read_text())

    def test_a_stop_at_which_a_resume_goes_on_lets_the_job_wait(self):
        said = "The product could not be compared: 3 comparisons in this session said nothing of the candidate (node_unavailable)."
        record = self.settle(execution.ProductPaused(said))
        self.assertEqual((record["status"], record["phase"], record["waits_for"], record["resume_available"]),
                         ("paused", "paused", "product_paused", True))
        self.assertNotIn("error", record)  # no failure of the job
        self.assertEqual(record["events"][-1]["message"], said)  # the order's own sentence is what the owner reads
        self.assertIn("product_paused", execution.WAITS)
        self.assertEqual(execution.ProductPaused(said).public_text, said)
        # The kept reference is not the sealed one: no resume, in the comparison's own sentence.
        said = "The product's reference is not the one this job sealed, so nothing is compared with it: a record changed"
        changed = self.settle(execution.ProductReferenceChanged(said))
        self.assertEqual((changed["status"], changed.get("waits_for"), changed["resume_available"], changed["error"]),
                         ("failed", None, False, "Not resumable: " + said))
        # The record of the hidden values is gone: no wait and no resume, in words that say what to do.
        gone = self.settle(execution.ProductSpaceChanged("The hidden values of this job's product can no longer be compared"))
        self.assertEqual((gone["status"], gone.get("waits_for"), gone["resume_available"]), ("failed", None, False))
        self.assertEqual(gone["error"], "Not resumable: " + execution.ProductSpaceChanged.public_reason)
        # Any other stop of the order is what it always was: a failure that offers its resume.
        failed = self.settle(RuntimeError("The freeze of the product job ran and left no sealed contract"))
        self.assertEqual((failed["status"], failed.get("waits_for"), failed["resume_available"]), ("failed", None, True))
        # Before the job's first checkpoint nothing continues it: the stop is no wait there.
        early = self.settle(execution.ProductPaused(said), checkpoint=False)
        self.assertEqual((early["status"], early.get("waits_for")), ("failed", None))

    def test_a_refused_step_of_the_order_is_the_order_s_to_count_and_no_bug_of_a_strategy(self):
        step = strategies.Step("deliver", {"reason": "r"}, caller=product.CALLER)

        def advance(strategy):
            with patch.object(job_runner, "_surface"), patch.object(job_runner.background, "busy", return_value=False), \
                    patch.object(job_runner, "_state", return_value=None), patch.object(strategies, "load", return_value=strategy), \
                    patch.object(job_runner, "_invoke", return_value={"outcome": "blocked", "reason": "not now"}):
                return job_runner._advance({"job_dir": "/nonexistent"}, hold=False)
        self.assertIs(advance(types.SimpleNamespace(next_step=lambda state: step, COUNTS_BLOCKED=True)), True)
        self.assertIs(product.COUNTS_BLOCKED, True)
        with self.assertRaisesRegex(RuntimeError, "Strategy chose a tool its state does not allow: deliver: not now"):
            advance(types.SimpleNamespace(next_step=lambda state: step))  # every other strategy: as it always was


class SampleFilm(product_film.FilmJob):
    """The order of a product job on the sample film's job, through its delivery."""

    def test_reductions_that_keep_the_film_are_delivered_and_one_that_alters_a_scene_is_repaired(self):
        self.start({"unit-shared": {"implement": ["ease"]}, "unit-scene-a": {"implement": ["header_a"]},
                    "unit-scene-b": {"implement": ["wrong header_b"], "repair": ["note", "fix"]}})
        self.assertEqual(self.play(until=None), strategies.DONE)  # through the delivery
        delivered = self.taken.pop()
        self.assertEqual((delivered[0], delivered[2]["outcome"], delivered[2]["gaps"], delivered[2]["match"]),
                         ("deliver", "succeeded", [], "exact"))
        self.assertEqual(delivered[2]["candidate"], ledger.candidate(read_state(self.config)))
        self.assertEqual(self.tools(), [
            *FREEZE, "start_from_original", "compare_product:probe", "compare_product:full",
            "collect_product_coverage",                                    # one more render of the original: a hint
            "run_parallel_agents", "compare_product:probe",               # the shared header and the driver
            "run_parallel_agents", "compare_product:probe",               # the two scenes: the film differs
            "revert_product_changes",                                      # back to what rendered it
            "revert_product_changes", "compare_product:probe",            # scene a alone: identical
            # scene b on top of it: the files of the merged layer again, whose comparison is on record (different):
            # a comparison is of the files, and is not made a second time for another name of them
            "revert_product_changes",
            "run_agent:repair", "save_candidate", "compare_product:probe",  # its author adds a note: still differs
            "run_agent:repair", "save_candidate", "compare_product:probe",  # and takes the fault out
            "compare_product:full"])
        self.assertEqual(self.taken[3][1:], ({"level": "narrow"}, {**self.taken[3][2]}))
        self.assertEqual((self.taken[3][2]["level"], self.taken[3][2]["files"]), ("narrow", len(sample.USED)))
        outcomes = [result["outcome"] for tool, _, result in self.taken if tool == "compare_product"]
        self.assertEqual(outcomes, ["identical", "identical", "identical", "different", "identical",
                                    "different", "identical", "identical"])
        # What is delivered: every unit reduced, the film's arithmetic as the original has it, nothing the render
        # does not read.
        held = self.held()
        self.assertEqual(sorted(held), sorted(sample.USED))
        self.assertNotIn("ease", held["src/common.h"])
        self.assertNotIn("Scene A, two travelling waves", held["src/scene_a.c"])
        self.assertIn("sin(40.0 * r - 3.0 * t)", held["src/scene_b.c"])
        self.assertTrue(held["src/scene_b.c"].startswith("#include") and held["src/scene_b.c"].endswith("/* looked again */\n"))
        self.assertEqual((held["render.sh"], held["tools/score.py"]), (self.original("render.sh"), self.original("tools/score.py")))
        # The driver's author changed nothing: its request left no candidate, and the layer was merged without it.
        first = next(result for tool, _, result in self.taken if tool == "run_parallel_agents")
        # The counting render came before any author, and whatever it gave, the order went on.
        counted = self.taken[6]
        self.assertEqual((counted[0], counted[1]), ("collect_product_coverage", {}))
        self.assertIn(counted[2]["outcome"], ("done", "none"))
        self.assertEqual([(entry["request"], entry["candidate_id"] is not None) for entry in first["requests"]], [(1, True), (2, False)])
        # The repair was told what differed: the second scene's frames, as positions; its unit; no digest.
        told = self.seen("unit-scene-b", "repair", 1)
        unit = told["product"]["unit"]
        self.assertEqual({key: unit[key] for key in ("ids", "files")}, {"ids": ["unit-scene-b"], "files": ["src/scene_b.c"]})
        if counted[2]["outcome"] == "done":
            # The branch the film never takes (the scene's usage message) is told by its lines as the file stands
            # for the repair, two lines further up than in the original (the first call took the comment above
            # them out), and with their text.
            first_range = unit["unrun_lines"]["src/scene_b.c"][0]
            self.assertEqual((first_range["lines"][0], first_range["text"][0]),
                             (5, 'fprintf(stderr, "usage: scene_b WIDTH HEIGHT FIRST COUNT\\n");'))
        else:
            self.assertEqual(sorted(unit), ["files", "ids"])
        command, = told["product_difference"]["commands"]
        self.assertEqual((command["id"], command["status"]), ("film-small", "different"))
        video = next(stream for stream in command["streams"] if stream["type"] == "video")
        self.assertEqual((video["first"], video["count"], video["differs"]), (sample.SCENE, sample.SCENE, [[sample.SCENE, 2 * sample.SCENE - 1]]))
        self.assertNotRegex(json.dumps(told), "[0-9a-f]{64}")
        # Two author calls for the layers and two repairs were counted; no call was made for a revert or a comparison.
        progress = read_state(self.config).progress
        self.assertEqual((progress["author_attempts"], progress["repair_attempts"]), (4, 2))

    def test_the_passages_the_scenes_repeat_are_moved_into_one_file_before_the_units_are_reduced(self):
        # The two scenes repeat seven lines of their main loops: fewer than a group is worth by the module's floor
        # (so the other tests of this class find none), and a group of its own with a lower one.
        floor = patch.object(product_passages, "MIN_SAVES", 100)
        floor.start()
        self.addCleanup(floor.stop)
        self.start({"passages-1": {"implement": ["share_wrong"], "repair": ["share_fix"]},
                    "unit-shared": {"implement": ["ease"]}, "unit-scene-a": {"implement": ["header_a"]},
                    "unit-scene-b": {"implement": ["header_b"]}})
        self.assertEqual(self.play(until=None), strategies.DONE)
        delivered = self.taken.pop()
        self.assertEqual((delivered[0], delivered[2]["outcome"], delivered[2]["gaps"]), ("deliver", "succeeded", []))
        self.assertEqual(self.tools(), [
            *FREEZE, "start_from_original", "compare_product:probe", "compare_product:full", "collect_product_coverage",
            "find_repeated_passages",
            "run_agent:implement", "save_candidate", "compare_product:probe",   # the group's author: the film differs
            "run_agent:repair", "save_candidate", "compare_product:probe",      # and takes the fault out
            "compare_product:full",                                             # the group's change at the delivered size
            "settle_repeated_passages",
            "run_parallel_agents", "compare_product:probe",                     # the shared header and the driver
            "run_agent:implement", "save_candidate", "compare_product:probe",   # scene a, the group's host
            "run_agent:implement", "save_candidate", "compare_product:probe",   # scene b, after it
            "compare_product:full"])
        calls = [params for tool, params, _ in self.taken if tool == "run_agent"]
        self.assertEqual(calls[:2], [{"role": role, "capabilities": ["unit-scene-a", "unit-scene-b"], "passages": "passages-1"}
                                     for role in ("implement", "repair")])
        self.assertEqual([call["capabilities"] for call in calls[2:]], [["unit-scene-a"], ["unit-scene-b"]])
        # What is delivered: the seven lines once, in a file of the first scene's unit that both scenes include,
        # and every unit reduced on top of it.
        held = self.held()
        self.assertEqual(sorted(held), sorted([*sample.USED, "src/shared_1.inc"]))
        self.assertIn("double t = f / FPS;", held["src/shared_1.inc"])
        for name in ("src/scene_a.c", "src/scene_b.c"):
            self.assertEqual((held[name].count('#include "shared_1.inc"'), "double t = f / FPS;" in held[name]), (1, False))
            self.assertTrue(held[name].startswith("#include"))
        # The repair was told what differed and which group its call is for; the delivery says what became of it.
        told = self.seen("passages-1", "repair", 1)
        self.assertEqual((told["product"]["passages"]["id"], told["product"]["unit"]["files"]),
                         ("passages-1", ["src/scene_a.c", "src/scene_b.c", "src/shared_1.inc"]))
        self.assertEqual(told["product_difference"]["commands"][0]["status"], "different")
        said = json.loads((self.directory / "public.json").read_text())["result"]["product"]["passages"]
        group, = said["groups"]
        self.assertEqual({key: said[key] for key in ("found", "kept", "reverted", "unchanged", "sent_back", "settled")},
                         {"found": 1, "kept": 1, "reverted": 0, "unchanged": 0, "sent_back": 1, "settled": True})
        self.assertEqual({key: group[key] for key in ("id", "units", "host", "file", "state", "repairs")},
                         {"id": "passages-1", "units": ["unit-scene-a", "unit-scene-b"], "host": "unit-scene-a",
                          "file": "src/shared_1.inc", "state": "kept", "repairs": 1})
        self.assertLess(group["tokens"]["after"], group["tokens"]["before"])
        self.assertEqual(said["tokens"], group["tokens"])
        # A new session finds the same end from the journal alone.
        begin_session(self.directory, "resumed")
        self.assertEqual(product.next_step(read_state(self.config)), strategies.DONE)

    def test_a_unit_no_repair_helps_is_put_back_and_the_others_keep_their_reductions(self):
        self.start({"unit-shared": {"implement": ["ease"]}, "unit-scene-a": {"implement": ["header_a"]},
                    "unit-scene-b": {"implement": ["wrong header_b"], "repair": ["note"]}})
        step = self.play()
        self.assertEqual(step.tool, "deliver")
        self.assertEqual(self.tools()[-10:], [
            "compare_product:probe",                                       # scene a alone: identical
            "revert_product_changes",                                      # scene b on top: the merged layer's files, which differ
            "run_agent:repair", "save_candidate", "compare_product:probe",
            "run_agent:repair", "save_candidate", "compare_product:probe",
            "revert_product_changes",                                      # put back
            "compare_product:full"])
        self.assertEqual(self.tools().count("run_agent:repair"), 2)
        held = self.held()
        self.assertEqual(held["src/scene_b.c"], self.original("src/scene_b.c"))  # put back, whole
        self.assertNotIn("ease", held["src/common.h"])
        self.assertNotIn("Scene A, two travelling waves", held["src/scene_a.c"])
        last = self.taken[-2]
        self.assertEqual((last[0], last[1]["unit"], last[2]["files"]), ("revert_product_changes", "unit-scene-b", ["src/scene_b.c"]))
        self.assertEqual(self.taken[-1][2]["outcome"], "identical")
        # A new session finds the same next step from the journal alone.
        begin_session(self.directory, "resumed")
        self.assertEqual(product.next_step(read_state(self.config)), step)


if __name__ == "__main__":
    unittest.main()
