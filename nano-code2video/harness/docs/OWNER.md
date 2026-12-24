# Repair a set package after the shot election

In a new team scene, set `owner_rounds` to the maximum number of attempts. For example,

    {"owner_rounds": 1, "owner_floor": "major", "owner_wait_min": 45}

The example gives the entire stage 45 minutes. With `owner_rounds` absent or zero there is no owner
stage, no change to the lead's handout or the lock command and no extra ledger. Solo scenes and
revisions of delivered scenes keep their own procedures.

With the switch on, the lead can limit a package to particular shots. The shot check counts the
package pixels in each proof crop. Stage `4-owner` runs between `4-shots` and `5-fix`, even if
`fix_min` is zero. It turns on the findings ledger (`closure` at least `report`). An explicit
`closure: "act"` keeps the usual shot and finish checks and their separate bounds.

## What needs the package

A region can declare `"only_shots": ["S2", "S3"]` in `regions.json`. Use this for separate sets or
a package with no contribution at all to the other shots. The list must be nonempty, use distinct
kept shot ids and include every shot with a matching `must_see` or named target. In any other shot
the builder removes its proxy and skips the package. The lock does not receive its source or helpers.
Set previews still assemble the full set.

By default every shot depends on all packages. A reflection, shadow, driver or imported helper
can matter even if the camera never sees the package. Neither a zero pixel count nor the lead's
`seen` table removes a dependency. The scheduler hashes the exact projected inputs for each lock,
including the shot files, package helpers, common modules, contract and data. The late advice
`PLANREVIEW.md` is omitted from that hash. The same projection of the proposed set determines
which shots need a new lock. Several edits to one shot cost one lock per round.

## Which findings reach an author

The stage collects the elected checklists, failed rules, preferences against the winner and open
ledger findings for that version or shot. This includes the close looks, target probes, flags and
photograph reviews available when the list is frozen. The earlier set critic's package notes stay
on record as earlier evidence. Only a current finding can reopen a package.

A check or an operator can use the existing ledger before this stage. For example, in Python with
the harness on the import path,

    import c2vtree, closure
    closure.add(run, 'operator', 'S2', 'joint', 'The pin floats above its socket.',
                level='address', owner='package:PIN+BODY', severity='major',
                frames=[14, 16], box=[.3, .2, .7, .6])

A frame window is inclusive. A box gives the left, top, right and bottom as fractions of the still.
If the cause is unknown, omit `owner`. A reviewer sees the context, original evidence, package list
and pixel counts. It can name a package or pair, use the unique largest package in a crop, or name
the shot, simulation, shared code or plan. Ties, unknown packages, missing seats and views that
cannot show the requested moment grant no authority to change a package. The lead owns unresolved
diagnoses. A finding that arrives after intake still has an owner in `findings.json`.

The allowed severities are `minor` (preference or small distraction), `major` (spoils the shot at
normal size, the default floor) and `critical` (breaks the action or contradicts the plan).
The shot author gets the shot findings in the usual fix review. Changes to the chosen data, the film's
shared module or the plan would affect earlier decisions or other scenes. Their reports go to
`owner/simulation.md`, `owner/shared.md` or `owner/plan.md` and the findings stay marked left.

## What one round does

Each package with an eligible finding gets one new session. Pairs and overlapping requests share
one writer. Independent writers can work in parallel. They get the actual set, elected shot code,
pictures, the earlier package reports that exist and `ORDERS.md`. A session can add or replace
only its own `region_id.py` and `region_id_*.py` files. The scheduler checks the publication and
compilation, rejects missing helpers and ignores edits elsewhere. A build with a failed pass or a
stand-in cannot serve as the author's composed scene.

A trial uses a separate copy of the set. Each changed shot must lock cleanly with no new failed
rules or loss beyond `fix_keep`. The original seats (same families and numbers, fresh sessions)
answer the question in the orders on the original and trial frames. Each cut uses the **original**
pixel box even if the subject moves. Close judges also get both strips at their original sample frames.
A different frame sample, a separate probe render without a matching lock proof, missing evidence
or byte-identical sets of pictures cannot prove a cure.

The result is `cured`, `still there`, `worse` or `unverified`. Every seat must agree to a cure.
The round travels as one set. Each writer who changed code must clear a finding, previous cures on
affected shots must hold, and a worse or unverified result keeps the earlier set. A repeated render
call on a named element, from distinct witnesses or across attempts, adds specific alternatives
from the craft cards to the next note. Multiple lines from one checklist count once.

Only the original unresolved orders can go round again. No edits, a missing lock or unverified
evidence ends the attempts. A fresh checklist on a retained lock replaces the earlier checklist for
the shot fixer. New findings get owners and cannot start more package sessions. The original election
remains in `stage/4-shots.json`. The decisions and dependency hashes in `stage/4-owner.json` link that
election to `stage/5-fix.json` and the farm. There is one delivery.

## With `compose`

A trial lock is no evidence without the report of its assembled scene. Once the lock task has ended,
the scheduler measures the trial against the lock it was built from. That is the elected lock, or the
lock an earlier round kept. The editors of this comparison are the packages edited in the round, as in
round 2. A part may move if `move_by` in its relation names its own package and that package was
edited. Any other move is reported as outside `move_by`. The package authors get the note on the
assembled scene and can write `out/LIMITS.md`. Their limits travel with every version built on a kept
round.

A finding of a kind the contract names fatal refuses the trial lock. The round is not kept and its
reason names the shot and the kinds. A report that is not there by the deadline ends the round too.
A later answer leaves no report. The lock of a kept round is the parent of the shot fix, the finish
and the delivery in `RUN/compose/shots`. Without `owner_wait_min` each round gets one more `lock_min`
for the measurement.

## Time and replay

Without `owner_wait_min`, allow `judge_min` for routing and, per round, `r2_min` for the writers,
the longest clock of the original locks and `judge_min` for review. All waits share one deadline from
the start of the stage. Zero minutes collects the findings without launching owner sessions. Work
already queued may finish later. A result after the deadline cannot change the decision.

The list, routes and decisions in `RUN/owner/` survive a scheduler restart. The stage restores its
input set before replaying verified edits. The farm checks the original authors and election, the
selected lock and the set used to make it. A normal `redo.py RUN --from 4-shots` takes back this
stage with the election. A later continuation inherits the delivered set and its package scopes.
There is no separate farm or import procedure.
