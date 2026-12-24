# Limitations

What does not work, what is not proven, and what this release does not try to do. The measurements behind each
point are in [docs/RESULTS.md](RESULTS.md); run names such as arm `c` are the runs listed there. Nothing on this
page is specific to one subject.

## What "Research Preview" means

v0.1.0 is a working research harness published so that others can read it, run it and measure it. On the one
cluster it was developed on, 15 of the 17 measured runs went from a brief to a film with no action by hand; one
failed and one needed an operator. It is not a product: there is no installer, no support for another
scheduler, and no promise that a film looks filmed.

- **The picture is not yet photographic.** The text every scene session receives says it plainly: of 126 frames
  of six earlier films, reviewers took none for a photograph at first sight ([SCENE.md](../SCENE.md), "Rules").
  The harness aims at footage that looks filmed; it does not reach it reliably.
- **Run-to-run variance is larger than the effect of any switch that was measured.** Two runs of one brief with
  byte-identical configs were preferred 85 : 15, 5 : 95 and 78 : 22 against each other in blind votes. A single
  run with a switch on against a single run with it off therefore proves nothing about picture quality
  ([RESULTS](RESULTS.md), "What the data shows").
- **One real cluster.** Every real run was made on one Slurm cluster with H100 nodes. Other clusters, other GPU
  types and other queue policies are untested.
- **The measured runs were made on trees before this release.** The release differs from them by the layout of
  the repository, the site settings and two fixes; see [RESULTS](RESULTS.md), "Which tree".

## Scope

| Limit | Detail |
|---|---|
| Slurm only | nodes are ordered with `sbatch` and looked at with `squeue`; there is no other back end and no single-machine mode beyond the smoke test |
| One Blender version | Blender 4.5 LTS (4.5.17 was used); the nodes run every program with Blender's own Python 3.11. Other versions are untested |
| NVIDIA GPUs, CUDA | farm workers render with Cycles on CUDA only; the tests fall back to the CPU in a test-only copy of the kit |
| Two commercial model CLIs | sessions are the Codex CLI and Claude Code, each with a paid login. With `no_codex` or `authors: "claude"` a run can use one family for authors; judges of two families need both. No open-weight model has been tried |
| Linux only | bubblewrap is the sandbox; no Windows or macOS. It hides `/home` and the real home by itself; any other file system only when the site file lists it under `box.hide` |
| Cost | a 10-second one-shot scene at 960 x 540 used 150 to 213 million model input tokens (about 98 % cached), $4 to $17 of the second model family, and 96 to 171 minutes; films of minutes at 4K used thousands of sessions and hundreds of allocated GPU hours ([RESULTS](RESULTS.md)) |
| Shared file system | every node and the login node must see the pool folder; state is files, so a slow or eventually consistent file system slows or confuses a run |
| No packaging, no CI | nothing is installed with `pip`; the tests run as Slurm jobs; there is no continuous integration. One test job runs the tests it is given, one after another, and is stopped after 3300 s: the whole suite (477 tests, more than seven hours of test time) needs several jobs side by side, and the tree ships no launcher that splits it ([QUICKSTART](QUICKSTART.md#3-prove-the-install-without-spending-anything)) |

## Time: the critical path of a one-shot scene

In the measured one-shot scenes no task waited for a node for more than seconds, and most GPUs of the pool were
idle most of the time. Time was set by three things that more nodes do not shorten.

| Step (serial) | arm `c` | operator `off` |
|---|---:|---:|
| lead session | 8 min | 8.1 min |
| slowest package author, then integration | 17.9, then 7.7 | 17.8, then 7.9 |
| shot author | 22.7 | 25.3 |
| **lock of the shot (one GPU)** | **11.1** | **23.5** |
| fix author | 11.4 | 11.9 |
| **lock of the fix (one GPU)** | **8.4** | **12.3** |
| farm, 240 frames | 2.8 | 8.0 |
| sound session after the picture | 13.8 | 14.3 |
| start to film | 113.8 min | 138.8 min |

1. **Five model sessions in series** (lead, package, shot, fix, sound): 75 to 80 minutes. Parallel work is used
   inside a step (packages, versions, candidates), not between steps.
2. **A lock renders on one GPU.** In the heavy scene the two locks took 36 to 39 minutes, a quarter of the run,
   and of 16.67 seconds per picture 16.53 were spent before the first sample, so fewer samples do not help.
   `lock_queue` spreads these pictures over idle farm GPUs and cut the lock from 3.9–4.0 to 1.4–2.9 minutes
   (clock scene) and from 8–11 to 4.8–5.7 minutes (arm scene). It is off by default and has not been measured
   on the heavy scene.
3. **The sound session that follows the picture starts when the farm opens** and takes 12 to 15 minutes, so the
   last stage waits for it even when the farm is done in seconds.

## Known problems

### Picture

- **The lead is a single point.** One lead session (about 8 minutes, about 2 % of a run's tokens) fixes the
  camera, the size and pose of the subject and the layout, and no later stage can change them. Two leads given
  the same brief and config planned two different workshops; the difference grew through every later stage. The
  lead is the one author whose work is made once and never chosen between.
- **Hands and grips measure as touching and do not read as gripping.** In four runs of a scene with a seated
  operator, the contact check reported a gap of 0.00 mm between glove and handle while reviewers described a
  mitten without finger gaps, an empty fist above the lever, fingers that do not close on the knob. The check
  measures the distance from the palm pad to the surface; a viewer looks at whether fingers wrap the object. No
  fix session repaired the hand in any of the four runs. The hand covered about 63 x 61 pixels at 960 x 540.
- **The medium lane (`medium`) lost its one blind comparison.** With baked gas for steam and smoke, the scene
  was preferred 19 : 81 against the same brief without the lane (one pair; the two sides delivered unequal
  versions). Reviewers described the baked steam as a solid cone and a white tube. The lane's seat judges
  motion on a coarse strip; nobody in the lane sees the volume rendered in the shot's light. The lead stage grew
  from 12 to 55 minutes. On the tree before the repair round (`medium_repairs`) the same scene failed outright.
- **Motion findings have nowhere to go.** Reviewers first see motion in stage 4, and motion that comes from
  data is fixed after stage 2. Every motion finding in the arm scene (3, 3 and 5 in three runs) and in the steam
  scene (5 and 7) stayed open to delivery. A fix session can mark a finding `DATA FIXED` because the
  underlying motion is locked. That label leaves the finding unresolved. Check the delivered shot against the
  original review comment before closing it.

### Judging

- **Close-look seats split by model family.** In the first pair of the operator scene, all 30 Codex close-look
  seats of each run answered "pass", while 21 and 16 of 30 Claude seats answered "fail". Over all four runs,
  Codex seats failed 6 of 138 looks and Claude seats 60 of 138. A result recorded as "3 of 6" was in every case
  the three Claude seats. Close-look seats are not calibrated against pictures with known faults.
- **A fix that wins its vote can be thrown away by one close look.** A fix preferred 12 : 0 was discarded
  because one detail went from 6 passes to 3; a resolution correction and two repaired details went with it.
  It happened again at 9 : 3.
- **Findings without a route back to an author.** Findings of the assembled-geometry check never reach a
  package author (829 on one lock, none routed). Temporal findings on farm frames arrive after the film is
  published. One "cannot confirm" answer in an owner round discards the whole round, including repairs that were
  confirmed; "cannot confirm" is also the default when a seat is missing, late or shown identical pictures.
- **A medium is judged by one seat of one family on one strip**, in 10 to 30 seconds. Two drains with the same
  parameters and bit-identical coarse measurements were once refused and once passed.
- **Some checks looked at nothing.** A reference check with no reference pictures reports "not checked"; a
  package made only of volumes covers 0 % of the picture for the checks, so its versions cannot be compared and
  its close looks have no crop.

### Scheduling

- **CPU tasks are placed by count, not by cores.** A node takes CPU tasks up to a number (30 on a CPU node, 60
  on a GPU node) whatever each task needs. Eight shards of the assembled-geometry check ran together on an
  8-core node at 13 to 19 minutes each (1 to 2 minutes on a GPU node), and four media bakes of 8 threads each
  were placed on an 8-core node while a 60-core node stood idle. In run steam `on2` an operator cancelled the
  8-core node by hand so that the bakes moved; that run's time is not an unattended number.
- **The scheduler can be hosted on a short-lived node.** On 90-minute CPU nodes every run longer than that
  restarted its scheduler once; no task was lost, but logs were repeated and one scheduler moved to a node with
  14 minutes left.
- **Hand-in deadlines have no margin.** Author sessions of the Codex family handed in between 576 and 599 of
  600 seconds; one version arrived 0.92 seconds late and ten minutes of work were void.
- **A session's clock can start before the session does** (a lead handed out at 0.1 minutes started at 3.9 and
  had 565 of 720 seconds left).
- **The farm's opening price is high.** It was 1.6 to 2.4 times the measured seconds per frame in four runs,
  which orders more nodes than needed.
- **A passing summary can include skipped motion checks.** The top-level `ok` in `proof.json` counts
  checks that returned a verdict. A lens that bends straight lines can prevent a picture comparison.
  Inspect `PROOF.md` for `not checked` and `NO VERDICT` before relying on the summary. Small camera movements
  and motion blur can also affect the measured displacement. Review the frames alongside the motion data.
- **A proof can miss the delivery.** The proof task ended 4 to 22 seconds after "scene finished" and the
  delivery was recorded as lacking it until collected; in one run the proof never ran because no CPU node lived
  long enough for its 40-minute limit.
- **Probe and walk limits do not scale with the scene.** A close-look probe with 16 more frames to render kept
  its 6-minute limit and timed out; the frame-by-frame walk of a lock stops at 90 seconds and covered 164 of 240
  frames in the heavy scene.

### Smaller defects

- A variant that swaps the data of a data-led scene (`steel`, `heavy`) fails every time (7 of 7 in the arm
  scene): the motion-blur steps change with the data and are compared as a protected value. The scene log still
  says "made".
- Sets were built at 3840 x 2160 when the contract asked for 960 x 540, so the first version of every shot
  failed `resolution_ok`; where the fix was rejected, the delivered version fails that rule.
- The loudness repair overshot by 1.05 dB in one run.
- The reason given to a second lead after a refusal is cut at 1,200 characters.

## Experimental options

Every option below is off by default. "Recommended" means the evidence inside runs supports it; it does not
mean the default was changed. The evidence is in [RESULTS](RESULTS.md), "Mechanisms".

| Option | Status | Why |
|---|---|---|
| `hard_versions` | recommended to try | the only mechanism that proved itself inside a run: 4 of 6 hard packages elected a version other than the one used by default, identical controls all tied, no added wall time |
| `lock_queue` | recommended to try | shorter locks in every run that had it; not yet measured on a heavy scene |
| `frame_tiles`, `asset_supply` | usable | cheap, off the critical path, their output was used |
| `owner_rounds` | experimental | both real rounds were discarded whole (one by the "cannot confirm" rule, one by a seam with `compose` that is fixed in this release but has not had a real run since) |
| `compose` | experimental | none of the declared relations failed; hundreds of findings inside one package; 19 minutes lost to task placement |
| `outcome_notes` | not recommended | replaced a 14-question checklist that raised 8 to 9 findings with 7 questions that raised none, in both runs |
| `asset_scout` | not recommended | 51 candidates offered, 1 used; matching is by keyword |
| `texture_check`, `texel_check` | no evidence | no usable finding at 960 x 540 |
| `sim_cands` with `motion_review`, `time_preview_min` | no evidence | changed no decision in two runs each; a second simulation session of 13 to 14 minutes, and 6 to 8 minutes on the critical path |
| `figure_kit` | not recommended | in both pairs the run without it was preferred (80 : 20, 92 : 8); variance between equal runs is as large, so this does not prove harm, and nothing shows a gain |
| `medium`, `medium_repairs` | experimental | see "Picture" above; if `medium` is used, keep `medium_repairs` at its default |
| `photo_floor`, `sound_library`, `asset_ledger`, `profile`, `accept_off`, `redo.py --from 5-fix`, `drivers/take.py --locks --only`, `drivers/second.py` | untested in real runs | covered by tests and dry starts only |

Combinations that were never run together, in tests or in real runs: `time_preview_min` with each of
`lock_queue`, `owner_rounds`, `compose` and `outcome_notes`; `medium` with `lock_queue`; `medium_repairs` with
`lock_queue`; `motion_review` with `figure_kit`. `compose` with `owner_rounds` is covered by tests and a dry
start since the fix, not by a real run. Three combinations are refused outright rather than run wrongly:
`drivers/second.py` on a scene with `owner_rounds`, `redo.py --from 5-fix` on a scene with `compose`, and
`kit/shotcheck.py --rules` as a source of lock pictures.

## Not proven for this release

The release candidate was checked on 2026-12-24, before its root files were moved into folders: a fresh
clone, the test suite, two dry starts, the smoke example and the config of the minimal example, all with
stand-in sessions ([RESULTS](RESULTS.md#checks-of-the-release-candidate-before-the-layout-change)). Those
checks are to be repeated on the final tree.

<!-- VERIFY: to be measured on the final tree: fresh clone, test suite, dry starts, smoke example, the minimal
example's config. Never measured so far: a real run on the release tree; the minimal example with real
sessions. -->

- **No real run** (model sessions and GPU rendering) has been made on the release tree. The 17 measured runs
  and the showcase films were made on earlier trees.
- **The minimal example has not been run with real sessions.** Its time and cost are expected, not measured.
  The production example has not been run either; its figures are an estimate.
- **Tests.** In the check before the layout change three tests did not pass: `pool_hold` and `pool_records` on
  GPU nodes (both passed on a CPU node), and `launch_start`, a test that looks for a line the release changed.
  A fourth, `real_restart`, was stopped at the limit of 900 s for one test in the suite run and passed when
  run again with a limit of 2400 s: with the default limit it can be cut.
- **One cluster.** Every check ran on the cluster the harness was developed on. The site file is new in this
  release; behaviour on a second cluster has not been observed.
- The examples under `examples/` are new in this release.
- Films of several scenes were made with earlier installs only (see the showcase in [RESULTS](RESULTS.md)); the
  film path of this tree is covered by tests with stand-in sessions.
- On a new root `tools/launch.sh POOL check` says `NOT OK` until the folder `ROOT/assets` exists, although the
  library is optional; an empty folder is enough.
