# Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""The strategy of a product job: a fixed order on the job's tools, with no controller's agent.

A product job's contract is what its render commands write (product_contract). Its order:

1. The freeze, in the job's own order (job_tools.freeze.order: the workspace, the reference renders
   of the original, the seal).
2. start_from_original: the original's own files become the first candidate, and EVERY declared
   command is rendered on it and compared, the quick one (the probe) and those that are delivered,
   before any author is called. This step is never left out: which files a render needs is read
   from a trace, and a trace can miss one (a directory that is listed, a link on a path, work it
   does not see). So the need set is a ladder: the first candidate is laid at the level narrow
   (what the renders read), and where one command of it differs, does not build or fails, again at
   the level wide (also what a listed directory holds), then with every tracked file; a level that
   holds no file more is passed over. Where the trace itself says that the render did what it cannot
   follow and what the wide level cannot make up for (BEYOND: io_uring, a mount, a chroot), the
   level after narrow is every tracked file at once. One that still differs with every tracked file
   is the end of the job, in a sentence that says whose fault it is not: no candidate's.
3. Once, before any author is called: the original rendered once more by each command that is
   delivered, with its compilers and its interpreter counting what ran (collect_product_coverage;
   where the product declares a space, by its quick command too, and never by a hidden value). It
   can only add a hint for the authors; the order goes on whatever it answers, and a refusal of it
   is taken for "no hint", as is a step that did not end (its worker died in it, it was stopped, it
   raised): the step is never taken a second time then, by whatever session. Such a render is slower
   than the delivered one, so the step holds each
   to a time limit of its own, and the order has it render only where the time left holds those
   limits beside what it owes after them (_coverage): where it does not, the step is asked to
   count nothing and to say so (``skip``), so that the journal and the job's events show why
   there is no hint. It is not asked where an author was called already.
4. The copies among the files, merged without a model as one change of its own (merge_identical_files:
   a file that is another's copy, byte for byte, becomes one line that includes the other, where
   only build steps read it). The result is rendered by the quick command like any change. Where
   its product differs, the copies that can stay merged are found by halving, each trial compared,
   and the others are put back. A job with no such copy is left as it was.
5. The passages that files of several units repeat, as a layer of its own before any unit's author
   (job_tools.product_shared). find_repeated_passages finds them without a model and joins the files
   that share them into groups; each group has one author call (``passages``: the group's id), which
   moves the group's repetition into one new file that counts for one unit of the group, its host.
   The groups' authors work at the same time, like the units of a layer, and what they left is
   rendered once; where the product differs, the groups are taken one at a time, a group whose
   change alters it gets its author again, twice at most, and is put back when that does not
   help (in a job that compares visually the groups are chosen as the units of a layer are:
   _fit, which a group's change goes through like a unit's). Where the job has a quick command,
   what the groups left is then rendered once by the delivered commands, before any unit is
   reduced on a file that uses a group's new file: a group whose change shows only at that size
   is put back there, with no repair (the groups one at a time where it differs), and not at the
   end, where every unit of it would lose its own reduction with it (_at_full_size).
   settle_repeated_passages ends the
   layer: the other units of a group that stays are worked on after its host (its ``ties``,
   handed to the layers like those of the merged copies).
   A job whose units repeat nothing is left as it was.
6. The units, layer by layer. A unit is a capability of the plan that owns files (a program's own
   sources, the files several programs share, the driver), and each unit has one author call of its
   own, however small it is: what a call changed is what can be found to alter the product and be
   put back alone, so the plan's scopes, which join small capabilities into one call, are not what
   this order calls by. The layers are those of the units' dependencies. The authors of a layer
   reduce their units at the same time, each in a workspace of its own (one unit: one call in the
   job's own), and what they changed is merged. The merged candidate is rendered once. Where its product
   differs, the layer's units are taken one at a time on top of the last candidate that rendered
   the product: a unit whose change alone alters it gets its author again, twice at most, with what
   differs, and is put back when that does not help. The other units keep their reductions. A
   unit's change is taken whole or not at all: everything that differs between the candidate that
   holds its settled change and the one before it, the files a repair wrote or a call added too.
   In a job that compares visually (the pictures within bounds: product_visual) the changes of a
   layer can be within the bounds each and outside them together. There the units are measured
   alone first and kept in the order of what they save over what they use of a bound; one that
   does not fit on the others goes back to its author once and is put back when that does not
   help (_fit).
7. Every command that is delivered (the tier full) is rendered on what is left, unless that holds
   the first candidate's files, whose comparison stands. Where one differs though the quick one did
   not, the units are taken one at a time again, at that size, on the first candidate's files, and
   those that alter it are put back. What that leaves was compared by the delivered commands alone,
   and the quick one has to render the product from the same files: where it does not, the newest
   change that is left is put back, and so on until both hold (_whole: one comparison of the quick
   command a round, at most as many rounds as changes were left, at worst the first candidate's files).
8. The delivery, asked for only once a comparison of every declared tier that the delivery itself
   will read (by the files, the contract and the place: acceptance.product_observations) found the
   product on exactly the files the job holds, and asked with ``require`` succeeded: at worst the
   original's files without what no render reads. A delivery with failures is no ending of this order.

What the order goes by is the job's own: the candidate the job holds and the files of each saved
candidate, never a candidate's name. A comparison is a verdict on the files it rendered, whichever
candidate held them, and a step counts for the files it ran on. Before a step the order looks at
what the job holds: where that is not the files the step is for (a step somebody took by hand, a
worker that died between a candidate and its journal line), the next step brings the job back to
them, and a step whose effect the job already holds is not asked again. So a resumed job has one
next step also after steps a host took by hand.

Three things are never the candidate's fault, and never end the job for good (execution.ProductPaused:
the job waits for its owner with every candidate, comparison and reduction kept, and a resume goes on):
- a comparison that says nothing of the candidate (``not_compared``, or a render that failed for
  one of MACHINE's reasons: the node, the verifier's tools, the sandbox, the decoder). It is taken
  again MAX_RETRIES times a session; a new session counts anew;
- a step that is refused where it stands, MAX_BLOCKED times in a row;
- a step the order would take again in one session though nothing changed since it took it (every
  loop has this bound: a comparison of the same files and an author's call for the same unit are
  asked once a session, a repair MAX_REPAIRS times).

And the clock is looked at before a comparison is asked (_time_for): where the time left does not
hold it and the delivered commands' comparison after it, the order stops reducing, compares the
last candidate it knows to render the product at the delivered size if the time holds that, and
delivers it; else the newest candidate of which every tier's comparison is on record, at worst the
first.

What is left out on purpose: a unit whose hand-in was refused is not asked again (its files stay as
they were); and the segment checks, which make the comparison of one unit cheap, are a later
slice's (until then every verdict is a whole render of the quick command).
"""
from __future__ import annotations

import time

from .. import execution as ex
from . import DONE, Step, Stop

CALLER = "strategy:product"
COUNTS_BLOCKED = True  # job_runner: a refused step of this order is no bug of it; the order counts it (_blocked)
PROBE, FULL = "probe", "full"
GOOD = ("identical", "within_tolerance", "within_bounds")  # a comparison's outcomes for a candidate that renders the product
NO_VERDICT = "not_compared"  # a comparison that says nothing of the candidate (a node, a tool, the batch's time)
# A comparison of the delivered commands without the hidden values of the product's space (compare_product with
# hidden false): what the layers of a product without a quick command are held to. Not a tier of the tool: the
# order's name for that comparison.
DECLARED = "declared"
GONE = "space_changed"  # why a hidden value was not compared, for good: the job's record of its hidden values is gone
# How a comparison's refusal begins where the kept reference is no longer the one the job sealed (job_tools.product:
# compare; a test holds the two together). No comparison, and nothing a second call or a resume could mend.
UNSEALED = "The product's reference is not the one this job sealed"
# Why a render failed that is the machine's and never the candidate's: such a comparison is no verdict either.
MACHINE = ("verifier_failed", "node_unavailable", "sandbox_missing", "decoder_changed")
VISUAL = "visual"  # the match of a comparison in a job that holds its film by the pictures its encoder reads
MAX_REPAIRS = 2  # author calls for one unit whose change altered the product, before it is put back
MAX_TOGETHER = 2  # candidates of several units' changes together that the fitting of one layer compares (_fit)
MAX_RETRIES = 2  # times a session takes a comparison again that gave no verdict, before the job waits
MAX_BLOCKED = 2  # times in a row one step may come back refused before the job waits
GROUP = 20  # the requests of one parallel group, at most (job_tools.workspaces.MAX_REQUESTS)
LADDER = ("narrow", "wide", "all")  # the levels the first candidate is laid at, in order (job_tools.product_steps.LEVELS)
# What a render did that its trace does not follow (product_trace: the graph's ``unseen``) and that the level wide
# does not make up for: that level adds the entries of the directories a render listed, and these three hide files
# of any directory. (``orphans`` alone asks for nothing: what such a process read is in the need set already.)
BEYOND = ("io_uring", "mount", "chroot")
COVERAGE = "collect_product_coverage"  # the step that counts what a render of the original runs: a hint, never more
# Why the order asks that step to render nothing (its ``skip``; job_tools.product_steps.SKIPS, a test holds the two
# together): the time the job has left does not hold the counting renders beside the comparisons it still owes.
NO_TIME = "no_time"
# The two steps around the authors of the repeated passages (job_tools.product_shared: FIND, SETTLE; a test holds
# the names together): the groups of files that share passages, and the end of their layer.
PASSAGES, SETTLED = "find_repeated_passages", "settle_repeated_passages"
AUTHORS = ("run_agent", "run_parallel_agents")  # the steps that call an author
MARGIN = 1.25  # of what a comparison took the last time, how much must be left before one is asked
KEPT = "Every candidate, comparison and reduction of the job is kept"


class _Next(Exception):
    """The program reached a step the journal does not hold: that step is the job's next. ``on``: the
    candidate whose files the job must hold when it is taken (None: whatever it holds)."""

    def __init__(self, step, on=None):
        super().__init__(step.tool)
        self.step, self.on = step, on


class _End(Exception):
    """The program ends the job here: ``stop`` (a Stop, or DONE)."""

    def __init__(self, stop):
        super().__init__("end")
        self.stop = stop


class _Short(Exception):
    """The time left does not hold the comparison the program would ask (and the delivery's after it)."""


def _fail(sentence):
    return _End(Stop(RuntimeError(sentence)))


def _pause(sentence):
    """The end of a session at which the job waits for its owner, with everything kept."""
    return _End(Stop(ex.ProductPaused(sentence)))


class _Walk:
    """The job's finished operations, read in order: ``do`` answers with the next one of them that
    is the step the program asks for, and raises the step where there is none. An operation that
    did not end well (blocked, stopped, failed) is no step taken; one that another caller made
    and the program does not ask for is passed over. ``good``: the newest candidate the program
    knows to render the product at the size it works at; ``start``: the first candidate."""

    def __init__(self, state):
        self.state = state
        self.ops = [op for op in state.history if op.get("status") == "ok" and op.get("kind", "op") == "op"]
        self.at, self.op, self.good, self.start = 0, None, None, None
        # The job's groups of repeated passages, once the order read them ({id: its units, the host first}), and whether
        # the journal holds the end of their layer already: a group has no author call that is not on record then.
        self.groups, self.settled = {}, False

    def do(self, tool, params=None, *, on=False, given=None):
        """The result of the step ``tool`` with ``params``: of the next operation from here on whose
        tool it is, whose parameters hold ``given`` (``params`` unless named) and, with ``on`` (a
        candidate id, or None for no candidate), that ran on the files that candidate holds."""
        params = dict(params or {})
        wanted = params if given is None else given
        for index in range(self.at, len(self.ops)):
            op = self.ops[index]
            had = op.get("params") or {}
            if (op["tool"] == tool and all(had.get(key) == value for key, value in wanted.items())
                    and (on is False or same(self.state, op.get("candidate"), on))):
                self.at, self.op = index + 1, op
                return op.get("result") or {}
        raise _Next(Step(tool, params, caller=CALLER), None if on is False else on)

    def after(self, result):
        """The candidate the job held once the step just found had ended: the one it made, else the
        one it ran on (never one the program computed: a step that made none changed nothing)."""
        return result.get("candidate_id") or self.op.get("candidate")


_PLANS = {}  # the job's plan as last read, by its file's path, with what the file was then (its time and size)


def _plan(state):
    """The job's plan. Read once for as long as its file is the same: the order asks for it at every unit."""
    path = state.job_dir / "plan.json"
    status = path.stat()
    stamp = (status.st_mtime_ns, status.st_size)
    if _PLANS.get(str(path), (None, None))[0] != stamp:
        _PLANS[str(path)] = (stamp, ex._read(path))
    return _PLANS[str(path)][1]


def units(state, ties=()):
    """The job's units in dependency layers: ``[[unit id, ...], ...]``. A unit is a selected capability
    that owns files; it comes after the units it declares as dependencies (scopes.layers), and the
    units of one layer do not build on each other. ``ties``: (a unit, the unit it needs since the
    copies among the files were merged) pairs: the unit of a copy that is now one line including
    another unit's file is worked on after that unit (``_copies``)."""
    from ..scopes import layers
    plan = _plan(state)
    kept = set(plan["selection"]["kept"])
    owning = [node["id"] for node in plan.get("capabilities") or () if node.get("id") in kept and node.get("files")]
    depends = {node["id"]: [name for name in node.get("depends_on") or () if name in owning]
               for node in plan["manifest"]["capabilities"] if node["id"] in owning}
    for unit, needs in ties:
        if unit in owning and needs in owning and needs not in depends.setdefault(unit, []):
            depends[unit].append(needs)
    return layers([{"id": name, "after": depends.get(name, [])} for name in owning])


def unit_files(state, unit):
    """The files the unit ``unit`` of the job's plan owns, as a set."""
    return {name for node in _plan(state).get("capabilities") or () if node.get("id") == unit for name in node.get("files") or ()}


def files_of(state, candidate):
    """The paths of the files the saved candidate ``candidate`` holds, as a set (its record's)."""
    return set(_record(state, candidate)["archive"]["files"])


_RECORDS = {}  # (job directory, candidate id) -> the candidate's record: a record is written once and never changes


def _record(state, name):
    from ..job_tools import ledger
    key = (str(state.job_dir), name)
    if key not in _RECORDS:
        reference = next((item for item in ledger.recorded(state.history, state.progress) if item["id"] == name), None)
        if reference is None:
            raise ex.CheckpointInvalid("The job's journal names a candidate it has no record of: " + str(name))
        _RECORDS[key] = ledger._content(state.job_dir, reference)
    return _RECORDS[key]


def changes(state, candidate, base):
    """The paths at which the saved candidate ``candidate`` differs from ``base`` (ids): what it
    added or changed and what it removed, sorted. Read from the two candidates' records (the
    digests and modes of their archives), which the ledger holds unchangeable: no archive is read,
    so the order costs the same however large the candidates are and however often it is asked."""
    from ..job_tools.authoring import changed_since
    changed, gone = changed_since(_record(state, candidate), _record(state, base))
    return sorted({*changed, *gone})


_SAME = {"state": None, "pairs": {}}  # same()'s answers for the state last asked about (a state is read once a step)


def same(state, one, other):
    """Whether two saved candidates hold the same files, bytes and modes (None: no candidate): what
    the order means by "the same candidate". A restore, a revert that changed nothing and a save of
    unchanged drafts each make a new name for files the job held before."""
    if one == other:
        return True
    if one is None or other is None:
        return False
    if _SAME["state"] is not state:
        _SAME.update(state=state, pairs={})
    key = (one, other) if one < other else (other, one)
    if key not in _SAME["pairs"]:
        _SAME["pairs"][key] = not changes(state, one, other)
    return _SAME["pairs"][key]


def orphans(state):
    """The candidates the job made that no finished operation of its journal names as its result,
    oldest first, each with how its record says it was made: ``[(id, made)]``. A worker that died
    between the checkpoint that sealed a candidate and the journal line of the step that made it
    leaves one (its record is the state head's until a journal line names it: ledger.record). The
    order takes such a candidate for the step's result and does not ask the step again."""
    from ..job_tools import ledger
    named = set()
    for op in state.history:
        result = op.get("result") or {}
        named.add(result.get("candidate_id"))
        named.update(entry.get("candidate_id") for entry in result.get("requests") or () if isinstance(entry, dict))
    return [(item["id"], _record(state, item["id"]).get("made") or {})
            for item in ledger.recorded(state.history, state.progress) if item["id"] not in named]


def unseen(state):
    """What the job's recorded render did that a trace does not follow, as a set of the names the
    trace gives them (the ``unseen`` of the graph the freeze left: JOB/product/graph.json); empty
    where the job recorded no graph."""
    try:
        graph = ex._read(state.job_dir / "product" / "graph.json")
    except (OSError, ValueError):
        return set()
    found = graph.get("unseen") if isinstance(graph, dict) else None
    return {name for name in found or () if isinstance(name, str)}


def ladder(state):
    """The levels the job's first candidate is laid at, in order: LADDER, without its middle where
    the trace says the render did one of BEYOND's."""
    return (LADDER[0], LADDER[-1]) if unseen(state) & set(BEYOND) else LADDER


def held(state):
    """The candidate the job holds (None before the first)."""
    from ..job_tools import ledger
    return ledger.candidate(state)


def verdict(found):
    """What a comparison's result ``found`` says: "good" (the product, within the original's own
    tolerance, or within the bounds of a job that compares by the pictures its encoder reads),
    "machine" (nothing of the candidate: ``not_compared``, or every command that did not
    render the product was not compared or failed for one of MACHINE's reasons), else "candidate"."""
    if found.get("outcome") in GOOD:
        return "good"
    rows = [row for row in found.get("commands") or () if isinstance(row, dict) and row.get("status") not in GOOD]
    if found.get("outcome") == NO_VERDICT or found.get("reason") in MACHINE or rows and all(
            row.get("status") == NO_VERDICT or row.get("reason") in MACHINE for row in rows):
        return "machine"
    return "candidate"


def _authorable(state, role):
    """Whether an author call of ``role`` can still start (the owner's attempts, tokens, repairs and
    the job's time): the order goes on without the call where it cannot."""
    from ..job_tools import authoring
    from ..repair_policy import behavior_repairs_left
    if authoring.authorable(state) is not None:
        return False
    return role != "repair" or behavior_repairs_left(state.config, state.progress) != 0


def _left(state):
    """The seconds to the end of the job's run time; None for a job whose record names none."""
    config = state.config
    if not ex._finite(config.get("deadline_epoch")) and not ("created_epoch" in config and "job_timeout" in config):
        return None
    return ex._deadline(config) - time.time()


def _cost(state, tier):
    """What a comparison of ``tier`` takes, by the job's newest one that gave a verdict; 0 before one."""
    for op in reversed(state.history):
        if (op.get("status") == "ok" and op.get("tool") == "compare_product" and _tier(op) == tier
                and verdict(op.get("result") or {}) != "machine" and ex._finite(op.get("duration_seconds"))):
            return op["duration_seconds"]
    return _cost(state, FULL) if tier == DECLARED else 0  # (before the first one without the hidden values: with them)


def _time_for(state, tier, last=False, before=0):
    """Whether the time left holds a comparison of ``tier`` and, unless it is the last one the
    delivery needs (``last``), the comparison of the delivered commands after it. ``before``: the
    seconds a step that is taken first may take at most (a limit of its own, which needs no margin)."""
    left = _left(state)
    if left is None:
        return True
    return left >= before + MARGIN * (_cost(state, tier) + (0 if last else _cost(state, FULL)))


def _tier(op):
    """The tier of the comparison ``op`` (DECLARED for one of the delivered commands without the hidden
    values); None for one of commands somebody chose, which is no tier's."""
    params = op.get("params") or {}
    if params.get("commands"):
        return None
    tier = params.get("tier") or PROBE
    return DECLARED if tier == FULL and params.get("hidden") is False else tier


def _asked(tier):
    """The parameters of the comparison of ``tier`` (a tier of the tool, or DECLARED)."""
    return {"tier": FULL, "hidden": False} if tier == DECLARED else {"tier": tier}


def _comparisons(state, tier, on):
    """The job's comparisons of ``tier`` on the files ``on`` holds, oldest first, whichever candidate held
    them. For DECLARED also the comparisons of the delivered commands with the hidden values that
    found the product: what renders with them renders without them."""
    return [op for op in state.history if op.get("status") == "ok" and op.get("kind", "op") == "op"
            and op.get("tool") == "compare_product" and same(state, op.get("candidate"), on)
            and (_tier(op) == tier or tier == DECLARED and _tier(op) == FULL and _good(op.get("result") or {}))]


def _compare(state, tier, on, last=False):
    """The verdict of the comparison of the tier ``tier`` on the files the candidate ``on`` holds: the
    newest result that says something of the candidate. Where there is none the comparison is the
    next step, while this session has taken fewer than 1 + MAX_RETRIES that said nothing (the
    job waits then) and the time holds it (_time_for; ``last`` as there)."""
    found = _comparisons(state, tier, on)
    settled = [op for op in found if verdict(op.get("result") or {}) != "machine"]
    if settled:
        return settled[-1].get("result") or {}
    if any(isinstance(row, dict) and row.get("reason") == GONE for op in found for row in (op.get("result") or {}).get("commands") or ()):
        # No comparison will ever say more: the hidden values this job drew cannot be read again.
        raise _End(Stop(ex.ProductSpaceChanged(
            "The hidden values of this job's product can no longer be compared (" + GONE + "): the job's record of them "
            "is gone, or the product's declaration changed since they were drawn")))
    here = [op for op in found if op.get("session") == state.session]
    if len(here) > MAX_RETRIES:
        reasons = sorted({str(row["reason"]) for op in here for row in (op.get("result") or {}).get("commands") or ()
                          if isinstance(row, dict) and row.get("reason")})
        raise _pause("The product could not be compared: " + str(len(here)) + " comparisons in this session said nothing "
                     "of the candidate (" + (", ".join(reasons[:5]) or "no reason was given") + "). That is the machine's "
                     "answer and not the candidate's. " + KEPT + ". Resume the job once the node and the verifier's "
                     "tools can run: it takes the comparison again")
    if not _time_for(state, tier, last):
        raise _Short()
    raise _Next(Step("compare_product", _asked(tier), caller=CALLER), on)


def _good(found):
    return verdict(found) == "good"


def tiers(state):
    """The tiers a product job compares its first candidate at, in order: the quick command where the
    product declares one, then the delivered ones. Without a declared quick command the first
    delivered one stands in for it (product_contract.probe), and one comparison says both."""
    from .. import product_contract
    block = product_contract.declared(state.config) or {}
    return (PROBE, FULL) if any(command.get("tier") == PROBE for command in block.get("commands") or ()) else (FULL,)


def working(state):
    """What the order compares while it works (after a layer, after one unit's change): the quick
    command where the product declares one. Without one it is the delivered
    commands, and for a product that declares a space of values those commands WITHOUT the hidden
    values (DECLARED): the hidden values are compared once, on what the job is about to deliver
    (and where the order then looks for the unit that alters them), not after every layer."""
    from .. import product_contract
    first = tiers(state)[0]
    return DECLARED if first == FULL and (product_contract.declared(state.config) or {}).get("space") else first


def _renders(state, candidate):
    """Whether every declared command renders the original's product from ``candidate``: the
    comparisons of each tier, the quick one first, up to the first that does not."""
    return all(_good(_compare(state, tier, candidate)) for tier in tiers(state))


def _saved(walk, state, before, reason):
    """The candidate the drafts of the author call just made were saved as: (its id, whether it holds
    other files than ``before``, the candidate the call started from); (None, False) for drafts
    integration refused (the drafts from before the call are back). Whether the files changed is
    read from the two candidates: a save that a new session makes again of drafts an earlier one
    saved already answers "unchanged", and the call's change is in them all the same."""
    saved = walk.do("save_candidate", {"reason": reason, "restore_drafts": True}, given={"restore_drafts": True})
    if saved.get("outcome") != "done":
        return None, False
    return saved["candidate_id"], not same(state, saved["candidate_id"], before)


def _put(walk, state, current, files, source, unit, reason):
    """The step that brings ``files`` of the candidate ``current`` to what ``source`` holds
    (revert_product_changes); returns the candidate the job holds after it. Not a step where none
    of them differs, and not asked again where the job made its result already and only the
    journal line is missing (orphans: a revert's candidate that holds ``current``'s files with
    these as ``source`` has them)."""
    files = sorted(set(files) & set(changes(state, current, source)))
    if not files:
        return current
    params = {"files": files, "candidate_id": source, "reason": reason, **({"unit": unit} if unit else {})}
    try:
        return walk.after(walk.do("revert_product_changes", params, given={"unit": unit, "candidate_id": source}, on=current))
    except _Next:
        for name, made in orphans(state):
            if (made.get("by") == "revert" and not same(state, name, current)
                    and set(changes(state, name, current)) <= set(files) and not set(changes(state, name, source)) & set(files)):
                return name
        raise


def _request(walk, role, name):
    """The request of the author call of ``role`` for ``name``: a unit, or a group of repeated passages
    (one of walk.groups: the call names the group and its units)."""
    if name in walk.groups:
        return {"role": role, "capabilities": list(walk.groups[name]), "passages": name}
    return {"role": role, "capabilities": [name]}


def _open(walk, state, role, names, tool, params, current):
    """Whether the order takes the author call ``tool`` with ``params`` of ``role`` for ``names`` (units,
    or groups of repeated passages) on ``current``: one that can start (the owner's limits allow
    it), or one the journal holds from here on. A group whose layer the journal holds settled has
    no call that is not on record: the tool refuses one, so the order asks none, neither where
    the job goes on with more to spend nor where the call on record ran on other files than these
    (a comparison that came out otherwise since)."""
    closed = walk.settled and any(name in walk.groups for name in names)
    if not closed and _authorable(state, role):
        return True
    return _made(walk, tool, params, on=current if closed else False)


def _settle(walk, state, tier, unit, good, current, repairs=True):
    """One unit whose change stands on top of a candidate that renders the product: ``current`` holds
    ``good``'s files and the unit's change (a unit, here and in what follows, or a group of repeated
    passages: _request). Returns the candidate the job holds once the unit is
    settled: ``current`` where it renders the product, a repaired one where the unit's author
    made it so (``repairs``: MAX_REPAIRS calls at most, while the owner's limits allow one; a
    number: that many at most; False: none), else a candidate with ``good``'s files again."""
    if _good(_compare(state, tier, current)):
        walk.good = current
        return current
    for _ in range(MAX_REPAIRS if repairs is True else int(repairs)):
        if not _open(walk, state, "repair", [unit], "run_agent", _request(walk, "repair", unit), current):
            break
        called = walk.do("run_agent", _request(walk, "repair", unit), on=current)
        if called.get("outcome") == "rejected":
            continue  # a call that left nothing to save: one of the unit's repairs all the same
        repaired, changed = _saved(walk, state, current, "The repair of " + _named(walk, unit))
        if repaired is None:
            continue
        current = repaired
        if changed and _good(_compare(state, tier, current)):
            walk.good = current
            return current
    walk.good = _put(walk, state, current, changes(state, current, good), good, unit,
                     "The change of " + _named(walk, unit) + " alters the product: its files are put back")
    return walk.good


def _counting(state):
    """The seconds the step that counts what the original runs may take at most: the time limits of
    its renders together, which the step itself holds them to (job_tools.product_steps.coverage_seconds:
    a few times what the reference's render of each delivered command took, by the sealed contract)."""
    from .. import product_contract
    from ..job_tools import product as reference, product_steps
    try:
        sealed = reference.contract(state.job_dir)
    except (OSError, ValueError):
        sealed = None  # no contract that can be read: the commands' own limits bound the step
    return product_steps.coverage_seconds(product_contract.declared(state.config) or {}, sealed)


def _coverage(walk, state, tier):
    """The renders that count what the original runs (COVERAGE), once and before the first author
    call. They can only add a hint, so nothing of the order depends on them: whatever the step
    answered, the order goes on; it is not asked where an author was called already (the hint
    would come too late for a call that is on record), or where the journal holds an attempt of it
    that did not end well. Where the time left does not hold it beside what the order owes, the
    step is asked to render nothing (``skip``: NO_TIME) and answers skipped: a line of the journal
    and one event say why the authors have no hint, as every other way the hint can be missing does.
    Such an attempt is one the tool refused, and just as much one that never ended (its worker
    died in it, it was stopped, it raised): what ended it can end it again, and a job that took
    the step again in every new session would never reach an author, for a hint. The step renders the delivered
    commands, each slower than the delivered render and each within a limit of its own, so what it
    is given is those limits together (_counting), and after them the time must still hold the
    comparison the order asks next and the delivered commands' after it (_time_for)."""
    ahead = walk.ops[walk.at:]
    called = next((index for index, op in enumerate(ahead) if op["tool"] in AUTHORS), len(ahead))
    if called < len(ahead) or any(op["tool"] == COVERAGE for op in ahead):
        return
    if any(op.get("tool") == COVERAGE and op.get("status") != "ok" for op in state.history):
        return
    short = _left(state) is not None and not _time_for(state, tier, before=_counting(state))
    raise _Next(Step(COVERAGE, {"skip": NO_TIME} if short else {}, caller=CALLER))


def _named(walk, unit):
    """What a reason calls the change of ``unit`` (None: the copies that were merged, a change of no
    unit; one of walk.groups: a group of repeated passages)."""
    if unit in walk.groups:
        return "the group of repeated passages " + unit
    return "the unit " + unit if unit else "the merged copies"


def _copies(walk, state, start, tier):
    """The merge of identical files as one change of its own, on the first candidate ``start``
    (merge_identical_files): returns (the candidate the job holds after it, the paths of the copies
    that stay merged, the (unit, the unit it needs since) pairs of those copies, for ``units``). The
    merged candidate is compared at ``tier`` like any change. Where its
    product differs, the copies that can stay are found by halving (product_segments.bisect: a
    trial is the first candidate's files with some of the copies merged, and its comparison), and
    the others are put back. Where an author was called before the step was taken (a job that goes
    on from such a journal), it comes too late for a change of its own and is not asked."""
    asked = {"reason": "The copies among the files, each replaced by a line that includes the file it is a copy of"}
    ahead = walk.ops[walk.at:]
    called = next((index for index, op in enumerate(ahead) if op["tool"] in AUTHORS), len(ahead))
    lost = next((name for name, how in orphans(state) if how.get("by") == "copies"), None)
    if any(op["tool"] == "merge_identical_files" for op in ahead[:called]):
        made = walk.do("merge_identical_files", asked, given={}, on=start)
    elif lost is not None:
        # The step's candidate, whose journal line was lost: its record holds what the line said of the units.
        made = {"outcome": "done", "candidate_id": lost,
                "ties": next(how.get("ties") for name, how in orphans(state) if name == lost)}
    elif called < len(ahead):
        return start, [], []  # an author was called before the step was taken: too late for a change of its own
    else:
        raise _Next(Step("merge_identical_files", asked, caller=CALLER), start)
    merged = made.get("candidate_id")
    if not merged:
        return start, [], []  # no copy to merge: the job is as it was
    changed = changes(state, merged, start)

    def ties(stay):
        """The units that need another since, by the copies that stay merged."""
        return sorted({(tie["unit"], tie["needs"]) for tie in made.get("ties") or () if tie["file"] in stay})
    if _good(_compare(state, tier, merged)):
        walk.good = merged
        return merged, changed, ties(changed)
    from ..product_segments import bisect
    now = [merged]

    def trial(subset):
        """The candidate that holds the first candidate's files with exactly ``subset`` of the copies merged."""
        now[0] = _put(walk, state, now[0], [name for name in changed if name not in subset], start, None,
                      "The product differs with the copies merged: these are the original's again")
        now[0] = _put(walk, state, now[0], subset, merged, None,
                      "These copies merged again, to see whether the product stays the same with them")
        return now[0]

    def test(subset):
        candidate = trial(subset)
        return True if same(state, candidate, start) else _good(_compare(state, tier, candidate))
    kept, _ = bisect(changed, test)
    walk.good = trial(kept)
    return walk.good, list(kept), ties(kept)


def _made(walk, tool, params, on=False):
    """Whether the journal holds the step ``tool`` with ``params`` from here on (without taking it);
    with ``on`` (a candidate), one that ran on the files that candidate holds."""
    return any(op["tool"] == tool and all((op.get("params") or {}).get(key) == value for key, value in params.items())
               and (on is False or same(walk.state, op.get("candidate"), on)) for op in walk.ops[walk.at:])


def _one_at_a_time(walk, state, tier, good, source, wrote, repairs=True, sources=None, chain=None):
    """The units ``wrote`` ({unit: the paths of its change}) of the candidate ``source``, whose product
    differs, taken one at a time on top of ``good`` (a candidate that renders it, whose files the
    job holds again first): each unit's files are brought to what ``source`` holds and the result
    is compared (_settle). Returns (the candidate the job holds at the end, which renders the
    product: ``good``'s files and the changes of the units that do not alter it; {unit: the paths
    of the change it keeps}: all that differs between the candidate that holds the unit's settled
    change and the one before it, so what a repair wrote beside the first call's files is the
    unit's too). ``chain``: a list that is given, for each unit that keeps a change and in the
    order they were taken, (the unit, the candidate its change stands on, the paths of the change)."""
    now = walk.good = _put(walk, state, source, changes(state, source, good), good, None,
                           "The product differs: the changed units are taken one at a time")
    kept = {}
    for unit, paths in wrote.items():
        taken = _put(walk, state, now, paths, (sources or {}).get(unit, source), unit,
                     "The change of " + _named(walk, unit) + " alone, on what renders the product")
        if same(state, taken, now):
            continue  # nothing of it differs any more
        settled = _settle(walk, state, tier, unit, now, taken, repairs)
        if not same(state, settled, now):
            kept[unit] = changes(state, settled, now)
            if chain is not None:
                chain.append((unit, now, kept[unit]))
        now = settled
    return now, kept


def used(found):
    """The largest share of a bound that the pictures of a candidate use, as a comparison's result
    ``found`` of a job that compares visually says it (each command's ``share``: 1 is the bound);
    0 where no command names one (every film is the original's, bit for bit)."""
    return max((row["share"] for row in found.get("commands") or () if isinstance(row, dict)
                and type(row.get("share")) in (int, float)), default=0)


def saved(state, candidate, base, paths):
    """How many bytes fewer the files ``paths`` hold in the saved candidate ``candidate`` than in
    ``base``: what a unit's change took out of its files (a file one of the two lacks counts as
    empty there). Read from the sizes of the files in the two archives: no file is opened."""
    from ..job_tools import ledger

    def size(name, path):
        try:
            return (state.job_dir / ledger.CANDIDATES / str(_record(state, name)["archive"]["attempt"]) / path).stat().st_size
        except OSError:
            return 0
    return sum(size(base, path) - size(candidate, path) for path in paths)


def most_comparisons(units):
    """The comparisons that settling one layer of ``units`` changed units costs at most in a job that
    compares visually, after the comparison of the layer's own candidate (_fit): one of each unit
    alone, MAX_TOGETHER of several units together, one of each unit on top of the changes that are
    kept, and one after each call of a unit's author (MAX_REPAIRS a unit at most). Taking the units
    one at a time (_one_at_a_time) costs at most ``units * (1 + MAX_REPAIRS)``: the fitting costs
    at most ``units + MAX_TOGETHER`` more, however the pictures of the changes add up."""
    return units * (2 + MAX_REPAIRS) + MAX_TOGETHER


def _fit(walk, state, tier, good, source, wrote):
    """The units ``wrote`` ({unit: the paths of its change}) of a layer's candidate ``source`` in a
    job that compares visually, where ``source`` does not render the product: which of the changes
    the job keeps on top of ``good`` (a candidate that does). Returns what _one_at_a_time returns.

    In such a job the changes of several units can be within the bounds each and outside them
    together, so which are kept is a choice, and the order decides it:

    1. Each unit's change is compared alone on ``good``'s files: whether it renders the product by
       itself, and how much of a bound its pictures use (``used``).
    2. The units that do are put in the order of what they save over what they use: the bytes a
       change takes out of its files (``saved``) over its share of a bound, the largest first, and
       before all of them the changes that the pictures do not show (share 0).
    3. The first candidate that is compared holds the longest beginning of that order whose shares,
       added up, stay within one bound. The figures do not add up exactly, so this is a guess
       that the comparison confirms: where that candidate is outside, the last unit of it is taken
       out and the rest compared again, MAX_TOGETHER candidates of several units at most: after
       that the first unit of the order is kept alone, and every other is tried in 4.
    4. Each unit of the order that is not in it is then put on top, one at a time: where the
       candidate stays within the bounds the change is kept, else it goes back to its author
       ONCE, who is told what the candidate reads with the change, and is put back where that
       does not help.
    5. A unit whose change alone does not render the product is settled last, as in any job: its
       author is called MAX_REPAIRS times at most, and the change is put back where that does not
       help.

    What it costs, for n units of which l do not fit and f fail alone: n comparisons for 1, one
    for 3 (none where the guess is one unit; one more where its last unit is taken out, and no
    more than MAX_TOGETHER), one for each of the n - guess - f units of 4 and one more after each
    of the l author calls, and for 5 what _settle costs. One at a time (_one_at_a_time) is n
    comparisons and those after the repairs: this order asks one or two more and keeps, of
    changes that do not fit together, those that save the most for what they use. It never asks
    more than most_comparisons(n), whatever the comparisons answer."""
    alone, share = {}, {}
    for unit, paths in wrote.items():
        taken = _put(walk, state, good, paths, source, unit,
                     "The change of " + _named(walk, unit) + " alone, on what renders the product")
        if same(state, taken, good):
            continue  # nothing of it differs any more
        found = _compare(state, tier, taken)
        alone[unit], share[unit] = taken, used(found) if _good(found) else None
    fits = [unit for unit in alone if share[unit] is not None]
    gain = {unit: saved(state, alone[unit], good, wrote[unit]) for unit in fits}
    # What a change saves over what it uses, the largest first; a change that uses nothing before every other.
    order = sorted(fits, key=lambda unit: (share[unit] > 0, -gain[unit] / share[unit] if share[unit] > 0 else -gain[unit]))
    chosen, total = [], 0
    for unit in order:
        if total + share[unit] > 1:
            break
        chosen.append(unit)
        total += share[unit]
    rest = order[len(chosen):]
    now, together = good, 0
    while chosen:
        paths = sorted({path for unit in chosen for path in wrote[unit]})
        if len(chosen) == 1:
            now = alone[chosen[0]]  # (compared in 1)
        elif set(paths) >= set(changes(state, source, good)):
            now = source  # (the layer's own candidate, which does not render the product)
        else:
            now = _put(walk, state, good, paths, source, None,
                       "The changes of " + str(len(chosen)) + " units of the layer together, on what renders the product")
        if _good(_compare(state, tier, now)):
            break
        together += now != source  # (the layer's own candidate was compared before the fitting began)
        # The unit that saves the least for what it uses is taken out and tried again in its turn; after
        # MAX_TOGETHER candidates of several units, every unit but the first of the order.
        back = chosen[1:] if together >= MAX_TOGETHER else chosen[-1:]
        del chosen[len(chosen) - len(back):]
        rest[:0] = back
        now = good
    walk.good = now
    kept = {unit: wrote[unit] for unit in chosen}
    for unit, repairs in [*((unit, 1) for unit in rest), *((unit, True) for unit in alone if share[unit] is None)]:
        # (On ``good``'s own files the unit's change alone is a candidate the job has: the same revert is not asked twice.)
        taken = alone[unit] if same(state, now, good) else _put(
            walk, state, now, wrote[unit], source, unit, "The change of " + _named(walk, unit) + ", on the changes that are kept")
        if same(state, taken, now):
            continue
        settled = _settle(walk, state, tier, unit, now, taken, repairs)
        if not same(state, settled, now):
            kept[unit] = changes(state, settled, now)
        now = settled
    return now, kept


def _groups(names):
    return [names[index:index + GROUP] for index in range(0, len(names), GROUP)]


def _layer(walk, state, number, names, current, tier=PROBE):
    """One layer's units ``names`` written and settled on top of ``current`` (a candidate that renders
    the product), each comparison at ``tier``. Returns (the candidate the job holds afterwards,
    {unit: the paths of the change it keeps in it}) or None where no author call can start any
    more (the owner's limits, the job's time). The groups of repeated passages are such a layer
    too (_passages: ``names`` are then groups of walk.groups, and ``number`` is 0)."""
    wrote = {}
    for group in ([names] if len(names) == 1 else _groups(names)):
        if len(group) == 1:
            unit = group[0]
            if not _open(walk, state, "implement", [unit], "run_agent", _request(walk, "implement", unit), current):
                return None
            called = walk.do("run_agent", _request(walk, "implement", unit), on=current)
            if called.get("outcome") == "rejected":
                continue
            made, changed = _saved(walk, state, current, "The repeated passages of the group " + unit + ", moved into one file"
                                   if unit in walk.groups else "The unit " + unit + ", reduced in place")
            if made is None:
                continue
            if not changed:
                current = made  # another name for the same files
                continue
            settled = _settle(walk, state, tier, unit, current, made)
            if not same(state, settled, current):
                wrote[unit] = changes(state, settled, current)
            current = settled
            continue
        requests = [_request(walk, "implement", unit) for unit in group]
        if not _open(walk, state, "implement", group, "run_parallel_agents", {"requests": requests}, current):
            return None
        merged = walk.do("run_parallel_agents", {
            "group": "split", "requests": requests,
            "reason": "Layer " + str(number) + " of the units: each reduced in place by its own author" if number else
                      "The groups of repeated passages: each moved into one file by its own author"},
            given={"requests": requests}, on=current)
        layer = merged.get("candidate_id")
        if not layer:
            continue  # no request's drafts were saved, or the merge was refused: the layer changed nothing
        # (The requests' results come in the requests' order, each with its number from 1.)
        mine = {group[entry["request"] - 1]: changes(state, entry["candidate_id"], current)
                for entry in merged.get("requests") or [] if entry.get("candidate_id")}
        mine = {unit: paths for unit, paths in mine.items() if paths}
        found = _compare(state, tier, layer)
        if _good(found):
            wrote.update(mine)
            current = walk.good = layer
            continue
        # A job that compares visually chooses which changes it keeps (_fit); every other takes them one at a time.
        together = _fit if found.get("match") == VISUAL else _one_at_a_time
        current, kept = together(walk, state, tier, current, layer, mine)
        wrote.update(kept)
    return current, wrote


def _at_full_size(walk, state, before, current, wrote):
    """The groups of repeated passages that stayed (``wrote``: {group: the paths of its change}, on
    ``before``'s files in ``current``), held to the delivered commands before a unit is worked on;
    returns (the candidate the job holds then, the groups that still stay). A job that works at
    the quick command compares the groups' changes by it alone, and every unit of a kept group is
    then reduced on files that use the group's new file: a group that alters only what the
    delivered commands show would be found after the last unit, and each of its units would lose
    its own reduction with it, for its files no longer build without the group's. So what the
    groups left is compared by the delivered commands once, here; where it differs the groups are
    taken one at a time on ``before``'s files and one that alters the product is put back, with
    no repair, as every change is at that size. A job that works at the delivered commands
    themselves has that comparison on record from the layer, and takes no step here. Nothing is
    asked where no group stayed (what the job holds then is what it held before the layer), or
    of a layer the journal holds settled without that comparison before its settle (a job that
    was settled before the order asked for it: the settle is taken once, and its units were
    worked on since)."""
    if not wrote:
        return current, wrote
    if walk.settled:
        ahead = walk.ops[walk.at:]
        end = next((index for index, op in enumerate(ahead) if op["tool"] == SETTLED), len(ahead))
        if not any(op["tool"] == "compare_product" and _tier(op) == FULL and same(state, op.get("candidate"), current)
                   and verdict(op.get("result") or {}) != "machine" for op in ahead[:end]):
            return current, wrote
    if _good(_compare(state, FULL, current)):
        return current, wrote
    return _one_at_a_time(walk, state, FULL, before, current, wrote, repairs=False)


def _passages(walk, state, current, tier):
    """The layer of repeated passages on ``current``, the candidate the merge of the copies left: returns
    (the candidate the job holds after it, {group: the paths of the change it keeps}, the (unit,
    the unit it needs since) pairs of the groups that stay, for ``units``, the candidate whose
    files hold the groups' changes alone). The find (PASSAGES) names the groups; a job whose
    units repeat nothing is as it was. Each group is one author call, and GROUP of them at a time
    are one layer (_layer: what they left is compared at ``tier`` once, a group whose change
    alters the product is repaired or put back, the others stay). What stayed is compared by the
    delivered commands before any unit is worked on (_at_full_size). Then the settle (SETTLED),
    whatever stayed and also where no further author can start (the owner's limits: the groups
    settled so far stay): it ends the layer for the job's saves and says which units need which
    since.

    The two tools take one find and one settle a first candidate, wherever they stand in the
    journal and whoever asked them, and refuse a second: so the order goes by the layer as the
    tools read it (product_shared.layer), not by the candidate it computes. A find with groups
    that is on record is the layer's, also one taken by hand before the order came here; a settle
    on record ends it, whatever the job held then, and nothing of a settled layer is asked again
    (_open). Where an author was called before the find was taken (a job that goes on from such a
    journal), the layer comes too late: no group is called, and a layer that such a find left open
    is settled at once, so that the units' saves are measured by unit."""
    from ..job_tools import product_shared
    asked = {"reason": "The passages that files of several units repeat, and the groups of files that share them"}
    settling = {"reason": "The groups of repeated passages are settled: every save is measured by unit again"}
    known = product_shared.layer(state)
    ahead = walk.ops[walk.at:]
    called = next((index for index, op in enumerate(ahead) if op["tool"] in AUTHORS), len(ahead))
    if known is None:
        if any(op["tool"] == PASSAGES for op in ahead[:called]):
            walk.do(PASSAGES, asked, given={}, on=current)  # the find that named no group on these files
        elif called == len(ahead):
            raise _Next(Step(PASSAGES, asked, caller=CALLER), current)
        return current, {}, [], current
    where = next((index for index, op in enumerate(ahead)
                  if op["tool"] == PASSAGES and (op.get("result") or {}).get("groups")), None)
    if where is not None and where > called:
        if known["settled"] is None:
            raise _Next(Step(SETTLED, settling, caller=CALLER))
        return current, {}, [], current
    if where is not None:
        walk.at += where + 1
    walk.groups = {name: list(group["units"]) for name, group in known["groups"].items()}
    walk.settled = known["settled"] is not None
    wrote, before = {}, current
    for names in _groups(list(walk.groups)):
        settled = _layer(walk, state, 0, names, current, tier)
        if settled is None:
            break  # no author call can start any more: the groups settled so far stay
        current, mine = settled
        wrote.update(mine)
    current, wrote = _at_full_size(walk, state, before, current, wrote)
    if not walk.settled:
        raise _Next(Step(SETTLED, settling, caller=CALLER), current)
    if _made(walk, SETTLED, {}):
        walk.do(SETTLED, settling, given={})
    done = known["settled"]
    # The groups' changes alone are what the settle's candidate holds, where it holds these files (its name is the
    # one the delivery's record of the layer goes by); else what the order holds here.
    alone = done.get("candidate") if done.get("candidate") and same(state, done["candidate"], current) else current
    return current, wrote, sorted({(tie["unit"], tie["needs"]) for tie in done.get("ties") or ()}), alone


def _evidence(state, tier):
    """What the delivery will read of ``tier`` on the code the job holds now, in the shape of a
    comparison's result (verdict): each command of the tier with the newest row that is evidence for
    this code as the delivery's acceptance reads evidence (the same files under the same contract,
    revisions and place: acceptance.product_observations, each command by its id); None where a
    command of the tier has no such row."""
    from .. import product_contract
    from ..job_tools import acceptance
    block = product_contract.declared(state.config) or {}
    wanted = ([product_contract.probe(block)["id"]] if tier == PROBE
              else [command["id"] for command in product_contract.commands(block, FULL)])
    rows = {}
    for _, content in acceptance.product_observations(state):
        rows.update({row["id"]: row for row in content.get("commands") or () if isinstance(row, dict) and row.get("id")})
    if not wanted or any(name not in rows for name in wanted):
        return None
    if tier == FULL:  # with what a comparison of the delivered commands renders beside them (a job's hidden values)
        from .. import product_space
        wanted += [name for name, row in rows.items() if name not in wanted and row.get("tier") in (FULL, product_space.TIER)]
    statuses = {rows[name].get("status") for name in wanted}
    outcome = next((status for status in ("not_built", "different", NO_VERDICT, "within_tolerance", "within_bounds", "identical")
                    if status in statuses or status == "different" and "failed" in statuses), NO_VERDICT)
    return {"outcome": outcome, "commands": [rows[name] for name in wanted]}


def _best(state, start):
    """The newest candidate of which a comparison of every declared tier is on record and found the
    product, by the journal: at worst the first candidate (``start``)."""
    wanted = tiers(state)

    def renders(candidate, tier):
        settled = [op for op in _comparisons(state, tier, candidate) if verdict(op.get("result") or {}) != "machine"]
        return bool(settled) and _good(settled[-1].get("result") or {})
    for op in reversed(state.history):
        if (op.get("status") == "ok" and op.get("tool") == "compare_product" and _tier(op) == FULL and op.get("candidate")
                and all(renders(op["candidate"], tier) for tier in wanted)):
            return op["candidate"]
    return start


def _deliver(walk, state, candidate):
    """The delivery of the files ``candidate`` holds; always raises (the next step, or the job's end).
    The job holds them first (_aligned brings it there). Then what the delivery will read is asked
    for every declared tier (_evidence): where it is not a comparison that found the product on
    this code, the tier's comparison is taken first, here and now. That is so when none was made,
    when the journal has one of the same files that the delivery does not read (another place,
    another contract), and when the delivery reads a difference the order's comparisons did not
    find (commands somebody compared by themselves). What that comparison finds is a verdict on
    these files like any other: where it differs on files that tier never rendered the product
    from (what the full-size stage left, by the quick command), the order's next reading puts a
    change back (_whole). Where the journal holds both answers of a tier for the same files, the
    difference is no change's: the comparison is asked once more in a session, and the job waits
    (_again). The delivery is asked with ``require`` succeeded: one the order did not mean is
    refused and not made."""
    step = Step("deliver", {"reason": "Every declared command renders the original's product from this candidate",
                            "require": "succeeded"}, caller=CALLER)
    if not same(state, held(state), candidate):
        raise _Next(step, candidate)  # (the step that is taken is the one that brings the job to these files)
    for tier in tiers(state):
        seen = _evidence(state, tier)
        if seen and verdict(seen) == "good":
            continue
        if not _time_for(state, tier, last=True):
            raise _pause("The time left does not hold the comparison the delivery needs (" + tier + "). " + KEPT
                         + ". Resume the job with more run time: it compares and delivers")
        _compare(state, tier, candidate, last=True)  # the next step where the journal has no verdict on these files
        # The journal has a verdict on these files that is not what the delivery reads: the comparison once more, here.
        raise _Next(Step("compare_product", {"tier": tier}, caller=CALLER), candidate)
    raise _Next(step, candidate)


def _refuted(state, tier, on):
    """Whether the journal's comparisons of ``tier`` say that the files ``on`` holds do not render the
    product: there is one that says something of the candidate, and none of them found the product.
    (Files of which the journal holds both answers are not refuted: that is no verdict on a change,
    and the delivery's own comparison of them decides, _deliver.)"""
    settled = [verdict(op.get("result") or {}) for op in _comparisons(state, tier, on)]
    return "candidate" in settled and "good" not in settled


def _whole(walk, state, current, chain):
    """What the full-size stage left, once the quick command holds on it too. ``current`` holds the
    first candidate's files with the changes of ``chain`` (_one_at_a_time), each of which was
    compared by the delivered commands on top of the ones before it, and by them alone: the quick
    command renders what is left for the first time when the delivery asks for its comparison
    (_deliver). Where that comparison does not find the product, it is a verdict like any other:
    the newest change that is left is put back (no author is asked, as in the stage itself), and
    the delivery asks the quick command of what is left then. That holds the delivered commands by
    the comparison the stage made of the same files, so a round costs one comparison of the quick
    command, and there are at most as many rounds as the stage left changes: at worst the job
    delivers the first candidate's files, which every declared command rendered. Returns the
    candidate to deliver."""
    for unit, under, paths in reversed(chain):
        if not any(_refuted(state, tier, current) for tier in tiers(state)):
            break
        current = _put(walk, state, current, paths, under, unit,
                       "The quick command's product differs on what the delivered size left: the change of "
                       + _named(walk, unit) + " is put back")
    return current


def _wrap_up(walk, state):
    """What the order does when the time does not hold the comparison it would ask (_Short): the
    comparison of the delivered commands on the last candidate it knows to render the product, where
    the time holds that one, and its delivery; else the delivery of the newest candidate of which
    every tier's comparison is on record (_best: at worst the first)."""
    best = _best(state, walk.start)
    if walk.good is not None and not same(state, walk.good, best):
        try:
            if _good(_compare(state, FULL, walk.good, last=True)):
                _deliver(walk, state, walk.good)
        except _Short:
            pass
    _deliver(walk, state, best)


def _program(walk, state):
    """The whole order of a product job against its journal (see the module); returns nothing: it ends
    by raising the next step (_Next), the job's end (_End) or that the time is short (_Short)."""
    from ..job_tools import freeze
    if state.checkpoint is None:
        for name in freeze.order(state.config):
            done = walk.do(name)
            if name == "capture_product_reference" and done.get("outcome") == "failed":
                said = "; ".join(str(problem) for problem in (done.get("problems") or ["its renders of the original failed"])[:3])
                if done.get("again") is True:
                    # Every problem is the machine's (the capture says so itself): nothing is said of the original.
                    raise _fail("The product's reference could not be made, for reasons that are the machine's and not "
                                "the original's (" + said + "). Nothing is said of the original, and no author was "
                                "called. Start the job again once its renders can run")
                raise _End(Stop(ex.BaselineUnusable("The product has no reference to hold a candidate to: " + said)))
        raise _fail("The freeze of the product job ran and left no sealed contract")
    walk.at = next((index + 1 for index in reversed(range(len(walk.ops))) if walk.ops[index]["tool"] == "seal_contract"), 0)
    if any(op["tool"] == "deliver" for op in walk.ops[walk.at:]):
        raise _End(DONE)  # (a delivery that was refused is no finished operation)
    # The first candidate: the original's own files, which must render every declared command's product, at
    # the first level of the ladder that does.
    start = None
    for level in ladder(state):
        try:
            laid = walk.do("start_from_original", {"level": level})
        except _Next:
            # (A first candidate whose journal line was lost: the tool would refuse to lay it a second time.)
            lost = next((name for name, made in orphans(state)
                         if made.get("by") == "original" and made.get("level", LADDER[0]) == level), None)
            if lost is None:
                raise
            laid = {"outcome": "done", "candidate_id": lost}
        if laid.get("outcome") == "unchanged":
            continue  # this level holds no file more than the one before it
        start = walk.start = laid.get("candidate_id")
        if start is None:
            raise _fail("The original's files could not be laid out as the first candidate")
        if _renders(state, start):
            break
    else:
        raise _End(Stop(ex.BaselineUnusable(
            "The original's own files, laid out as a candidate with every tracked file of its commit, do not "
            "render the product the reference holds in a fresh export. That is no fault of a candidate: no "
            "author was called. The render reads something that is no tracked file of the commit, or the "
            "place the candidate is rendered in is not the place the reference was")))
    # The units, layer by layer, each layer held to the quick command (to the delivered ones where the product
    # declares no quick one: every comparison is then a full one, and none is owed at the end).
    wrote, quick = {}, working(state)
    walk.good = start
    _coverage(walk, state, quick)
    # The copies among the files, merged before any author is called: a change of no unit, kept like one (None).
    current, copies, ties = _copies(walk, state, start, quick)
    if copies:
        wrote[None] = copies
    # The passages that files of several units repeat, each group of them moved into one file by one author: a
    # layer before the units', whose changes are kept like a unit's (by the group's id).
    current, shared, tied, alone = _passages(walk, state, current, quick)
    wrote.update(shared)
    ties = sorted({*ties, *tied})
    laid = files_of(state, start)
    # The layers, with what the merged copies and the groups that stayed tied: the unit of a copy comes after the unit
    # of the file it includes, a group's other units after its host.
    for number, names in enumerate(units(state, ties), 1):
        names = [name for name in names if laid & unit_files(state, name)]  # a unit none of whose files is laid has no call
        if not names:
            continue
        settled = _layer(walk, state, number, names, current, quick)
        if settled is None:
            break  # no author call can start any more: what is reduced so far is compared and delivered
        current, mine = settled
        wrote.update(mine)
    # Every delivered command, on what is left; then the delivery. What holds the first candidate's files was
    # compared with them: a comparison is of the files, whichever candidate holds them.
    # (A group's change is taken from the candidate the layer left, the units' from the last one: the last
    # candidate holds a group's files with what the units' authors made of them since, and that is the units'.)
    chain = []
    if quick != FULL and not same(state, current, start) and not _good(_compare(state, FULL, current, last=True)):
        current, _ = _one_at_a_time(walk, state, FULL, start, current, wrote, repairs=False,
                                    sources=dict.fromkeys(shared, alone), chain=chain)
    # What that stage left was compared by the delivered commands alone: the quick command has to hold on the
    # same files (the delivery asks for its comparison), and a change is put back while it does not.
    _deliver(walk, state, _whole(walk, state, current, chain))


def _unsealed(state):
    """Why the job ends for good where its last step was a comparison that the tool refused because the
    kept reference is not the one the job sealed (UNSEALED): the refusal's own sentence, else None.
    Such a refusal is no comparison, and no refused step to take again."""
    last = [op for op in state.ops if op.get("kind", "op") == "op"][-1:]
    reason = str((last[0].get("result") or {}).get("reason") or "") if last else ""
    return reason if last and last[0]["tool"] == "compare_product" and last[0].get("status") == "blocked" \
        and reason.startswith(UNSEALED) else None


def _blocked(state, step):
    """Why the job waits rather than take ``step`` again: the same step came back refused MAX_BLOCKED
    times in a row in this session; None otherwise."""
    last = [op for op in state.ops if op.get("kind", "op") == "op"][-MAX_BLOCKED:]
    if len(last) == MAX_BLOCKED and all(op["tool"] == step.tool and op.get("status") == "blocked" for op in last):
        reason = (last[-1].get("result") or {}).get("reason") or "no reason was given"
        return ("The step " + step.tool + " of the product job is refused where it stands (" + str(MAX_BLOCKED)
                + " times in a row): " + str(reason) + ". " + KEPT + ". Resume the job once what the reason names is mended")
    return None


def _aligned(state, found):
    """The step to take for the program's next step ``found``: the step itself where the job holds the
    files it is for, else the step that brings the job to them (its candidate was made by a step
    the program did not ask for, or a step's journal line was lost after its candidate was sealed)."""
    now = held(state)
    if found.on is None or now is None or same(state, now, found.on):
        return found.step
    return Step("revert_product_changes", {
        "files": changes(state, now, found.on), "candidate_id": found.on,
        "reason": "The job holds other files than the order goes on from: they are brought back to those"}, caller=CALLER)


def _again(state, step):
    """Why the job waits rather than take ``step``: this session took the same step already and
    nothing changed since that would let it end otherwise; None where it may be taken. A comparison
    of the files the job holds that gave a verdict is not asked again (one that gave none
    MAX_RETRIES times more); a group of authors and a first call for a unit are asked once a
    session, a repair of a unit MAX_REPAIRS times; a revert of the same files to the same
    candidate's once on the same files."""
    now = held(state)
    taken = [op for op in state.ops if op.get("kind", "op") == "op" and op.get("status") == "ok" and op["tool"] == step.tool]
    had = lambda op, *keys: all((op.get("params") or {}).get(key) == step.params.get(key) for key in keys)
    if step.tool == "compare_product":
        mine = [op for op in taken if _tier(op) == _tier({"params": step.params}) and same(state, op.get("candidate"), now)]
        over = any(verdict(op.get("result") or {}) != "machine" for op in mine) or len(mine) > MAX_RETRIES
    elif step.tool == "run_parallel_agents":
        over = any(had(op, "requests") for op in taken)
    elif step.tool == "run_agent":
        count = sum(1 for op in taken if had(op, "role", "capabilities", "passages"))
        over = count >= (MAX_REPAIRS if step.params.get("role") == "repair" else 1)
    elif step.tool == "revert_product_changes":
        over = any(had(op, "files", "candidate_id", "unit") and same(state, op.get("candidate"), now) for op in taken)
    else:
        return None
    if not over:
        return None
    return ("The order of the product job would take the step " + step.tool + " again, which this session took with the "
            "same parameters, and whose result did not let the order go on. " + KEPT + ". Resume the job: a new "
            "session reads what the job holds and takes the step once more; where it stops here again, the "
            "job's journal shows the step and its result")


def next_step(state):
    """The next step of a product job: the first step of its order that its journal does not hold
    (see the module), DONE once it is delivered, or the Stop that ends it or lets it wait."""
    changed = _unsealed(state)
    if changed:
        return Stop(ex.ProductReferenceChanged(changed))
    walk = _Walk(state)
    try:
        try:
            _program(walk, state)
        except _Short:
            _wrap_up(walk, state)
    except _Next as found:
        step = _aligned(state, found)
        stuck = _blocked(state, step) or _again(state, step)
        return Stop(ex.ProductPaused(stuck)) if stuck else step
    except _End as ended:
        return ended.stop
    raise RuntimeError("The order of a product job ended without a step")  # the program always raises


peek = next_step  # the order never asks anyone
