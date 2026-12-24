# Results

Measured data, each number with its conditions. Two kinds of result are kept apart:

- **Development runs** (below): 17 real runs on four briefs, made to measure the harness. They are small on
  purpose: one shot of 10 seconds, 240 frames at 960 x 540, with sound.
- **Showcase films** ([further down](#showcase-films)): three longer films at 3840 x 2160, made with earlier
  installs, with what was done by hand along the way.

What follows from these numbers for a user is in [docs/LIMITATIONS.md](LIMITATIONS.md).

## Which tree

None of the runs on this page was made with v0.1.0 itself.

| Runs | Tree | What it is |
|---|---|---|
| reference runs `f6` | install `917e72ac12` (2026-12-21) | the harness before this round of work, with Claude authors (`authors: "claude"`) |
| clock `a` | development snapshot `rc0`, install `9b0390db42` | control |
| clock `b`, `c` | development snapshot `rc1`, install `23688cc9bc` | |
| arm (7 runs), operator (4 runs), steam `off`, steam `on` | development snapshot `rc4`, install `ef7b6094cb` | the candidate of the round |
| steam `on2` | `rc4` plus the medium repair, install `b90279dbab` | |

v0.1.0 is `rc4` plus two fixes (the medium repair, and the assembled-geometry check inside an owner round), plus
the site settings file, the examples and these documents, and a layout that changed in two steps. In an earlier
tidy-up the modules that are only imported moved into six folders; for that tree the prompts of every role and
profile (20,568 texts), the output of 147 commands and the settings reference were compared and found identical
to `rc4`, and the test suite and five dry starts passed. In the layout change, the last change before the
release, the programs that are started or named by their path moved from the root into folders by what they do
(the [README](../README.md#where-things-are) says where things are).
<!-- VERIFY: the comparison with the tree before the layout change, and the checks, on the final tree -->
Install ids are those of the development history.

### Checks of the release candidate before the layout change

Made on 2026-12-24 on the release candidate as it stood before its root files were moved into folders, on the
cluster it was developed on. Every one of them uses stand-in sessions; none calls a model. They are a record
of that tree, not of the final one.

<!-- VERIFY: every check of this table is to be measured again on the final tree: fresh clone, test suite, dry
starts, smoke example, the minimal example's config. -->

| Check | Result on the release candidate before the layout change |
|---|---|
| Fresh clone: site file, `init`, `check`, the clean-checkout rule | 16 of 16 steps passed. The frozen copy of the install is file for file the commit; `init` refuses a changed tracked file and an untracked file, says why and makes nothing, and accepts the checkout once it is clean again. On a new root `check` says `NOT OK` until the folder `ROOT/assets` exists; an empty one is enough |
| Test suite | 477 tests ran, 474 passed. One of the 474, `real_restart`, was stopped in the suite run at the limit of 900 s for one test and passed when run again with a limit of 2400 s (718 s). Not passed: `pool_hold` and `pool_records` (they expect a node without a visible GPU; both passed when run on a CPU node) and `launch_start` (a test that looks for a line of text the release changed; the test is being corrected) |
| Settings reference and program map | both agree with the programs (362 settings) |
| Dry starts | two, both `DRY START PASS`. Each ran with stand-in sessions from the lead to the go-ahead gate of the farm, waited there, was resumed and opened its farm, after 909 s and after 981 s. One had the medium lane on; the other had several versions, owner rounds, the lock queue and compose |
| Smoke example | `SMOKE PASS`: a scene of stand-in sessions went from its lead to `film_4k.mp4` and `film_1080.mp4` in 554 s on one CPU node, Cycles on the CPU |
| Config of the minimal example, stand-in sessions | `SMOKE PASS`: from lead to film in 321 s on one GPU |
| Minimal example, prepared | `init`, `check` (every line ok) and the run made; the supply was not started, so nothing ran |
| Scan of the tree for machine-specific names | passed; it notes that the licence is still to be chosen |

<!-- VERIFY: never measured so far: a real run with model sessions on the release tree; the minimal example
with real sessions; the Quick Start walked through as written. -->
**No real run with model sessions has been made on the release tree.** Every run and every film on this page
was made on an earlier tree, as the table at the head of this section says.

## Conditions of the development runs

| | |
|---|---|
| Scene | one shot, 240 frames, 10 s, 960 x 540, with sound; `mode: team` |
| Recipe | the same config of 75 keys in every run, apart from the camera kind and the options under test: at most 5 packages, one candidate per shot, no research, motion led by data (`data`) with its proof, the asset library, the operator kit, sound that follows the picture, and the checks that act (`closure`, `qc_act`) |
| Authors | Codex CLI sessions, model `gpt-6.3-astra`, effort `ultra` (reference runs `f6`: Claude Code sessions) |
| Judges and reviewers | Codex CLI seats and Claude Code seats (model `claude-fable-5-2`), mixed |
| Rendering | Blender 4.5 LTS, Cycles, on H100 GPUs of one Slurm cluster |
| Pools | clock `a` ran alone in a pool limited to 20 GPUs and its nodes held 7.0 GPU hours; the other runs shared pools limited to 48 or 80 GPUs with up to six other runs. All pools together held at most 47 GPUs at one time and about 135 GPU hours in all |
| Hands | no action by hand in 15 runs; steam `on` failed; steam `on2` had one action by an operator (below) |
| When | 2026-12-23 and 2026-12-24 |

The four briefs: the movement of a mechanical pocket watch seen very close (**clock**); a six-axis robot arm
that sets housings from a conveyor into a fixture (**arm**); a forklift operator seen from behind his right
shoulder, one hand on the wheel and one reaching for a lever (**operator**); a steam locomotive standing at a
platform at dawn, "the film is about its steam" (**steam**). Clock and arm had been run before; operator and
steam were written for this round as two generally hard cases, a human figure and a participating medium.

## The 17 runs

Minutes are from the start of the run to "scene finished". Sessions are model sessions (Codex + Claude); code
tasks are programs without a model (builds, locks, checks). Codex input is in million tokens, of which about
98 % were cache hits. Claude cost is in US dollars as the CLI computed it. Render GPU hours are the farm's time
on the final frames only.

| Brief | Run | Options that differ from the control | Minutes | Sessions | Code tasks | Codex input (M) | Claude ($) | Render GPU h |
|---|---|---|---:|---:|---:|---:|---:|---:|
| clock | `a` | control (`rc0`) | 99.5 | 59 | 18 | 172 | 5.49 | 0.53 |
| clock | `c` | control (`rc1`) | 95.8 | 73 | 19 | 150 | 7.11 | 0.87 |
| clock | `b` | `hard_versions` 3, `owner_rounds` 1, `lock_queue` | 108.0 | 136 | 28 | 191 | 12.93 | 0.70 |
| arm | `c` | control | 113.8 | 92 | 19 | 175 | 6.79 | 0.43 |
| arm | `c2` | control, repeated | 114.9 | 67 | 19 | 162 | 4.71 | 0.40 |
| arm | `x` | `hard_versions` 3, `owner_rounds` 1, `lock_queue`, `compose` | 156.4 | 120 | 69 | 213 | 16.82 | 0.39 |
| arm | `y` | `frame_tiles`, `outcome_notes`, `asset_scout`, `asset_supply`, `texture_check`, `texel_check` | 108.9 | 93 | 19 | 173 | 6.56 | 0.43 |
| arm | `y2` | as `y`, repeated | 116.6 | 93 | 19 | 166 | 7.24 | 0.43 |
| arm | `z` | `sim_cands` 2, `motion_review`, `time_preview_min` 6 | 119.3 | 72 | 28 | 170 | 9.86 | 0.40 |
| arm | `z2` | as `z`, repeated | 118.2 | 98 | 29 | 160 | 12.05 | 0.39 |
| operator | `off` | control | 138.8 | 108 | 19 | 207 | 8.51 | 1.04 |
| operator | `off2` | control, repeated | 133.6 | 116 | 19 | 194 | 8.82 | 0.72 |
| operator | `on` | `figure_kit` | 137.4 | 107 | 19 | 192 | 6.88 | 0.74 |
| operator | `on2` | `figure_kit`, repeated | 134.7 | 128 | 19 | 197 | 11.82 | 0.86 |
| steam | `off` | control | 120.4 | 58 | 19 | 172 | 4.21 | 0.84 |
| steam | `on` | `medium` | failed at 32.1 | – | – | 6 | 0 | – |
| steam | `on2` | `medium`, `medium_repairs` 2 | 170.8 (one action by hand) | 60 | 27 | 189 | 4.50 | 0.52 |

Reference runs with the earlier harness and Claude authors: clock `f6` 65.3 minutes, 46 sessions, $74.38; arm
`f6` 74.7 minutes, 67 sessions, $79.22.

**Totals of the round.** About 2.9 billion Codex input tokens in the 17 runs (clock 513 M, arm 1,218 M,
operator 790 M, steam 367 M) and $134.3 for the Claude seats inside them. The blind votes between films
(below) were made outside the runs and were not metered separately.

### Minutes per stage

| Stage | clock `c` | clock `b` | arm `c` | arm `x` | operator `off` | steam `off` | steam `on2` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `1-lead` | 11.7 | 11.8 | 12.3 | 12.2 | 12.2 | 12.2 | 54.6 |
| `2-build` | 22.9 | 25.1 | 25.8 | 45.0 | 26.1 | 26.0 | 25.9 |
| `3-look` | 0.7 | 0.8 | 1.0 | 2.0 | 1.2 | 1.5 | 1.5 |
| `4-shots` | 27.4 | 26.4 | 35.0 | 32.4 | 50.2 | 38.8 | 40.4 |
| `4-owner` | – | 15.9 | – | 17.8 | – | – | – |
| `5-fix` | 18.5 | 14.6 | 24.6 | 30.8 | 34.2 | 24.6 | 32.2 |
| `6-farm` | 7.5 | 0.1 | 2.8 | 0.1 | 8.0 | 5.8 | 4.4 |
| `6b-qc` | 0.7 | 0.1 | 0.9 | 0.1 | 0.5 | 0.1 | 0.3 |
| `7-film` | 5.8 | 12.6 | 10.8 | 15.2 | 5.8 | 10.7 | 10.7 |
| start to film | 95.8 | 108.0 | 113.8 | 156.4 | 138.8 | 120.4 | 170.8 |

No stage in any run was ended by its clock, and no run stopped to wait for a person. Time is stable between
equal runs: the two runs of one config differ by 1 to 8 minutes in all and by less than 3 minutes in each stage
(arm `y2`'s 7 extra minutes are one slow lock). The serial steps that set these times are in
[LIMITATIONS](LIMITATIONS.md), "Time".

### Steam `on` and `on2`

`on` (tree `rc4`) failed at 32.1 minutes: the medium seat asked for changes in all four coarse bakes of the
first lead's plan, the harness discarded the plan, a second lead started again, three of its four media passed
and one was refused, and the scene failed. `on2` ran the same brief on the tree with the repair round: one
medium was refused, one author session of 11 minutes changed three solver inputs, the bake was repeated in 33
seconds and passed; the other three media were not redone.

`on2` is not an unattended number. Four full bakes of eight threads each were placed on a CPU node with eight
cores while a node with 60 cores stood idle; after 16 minutes an operator cancelled the small node, and the
three unfinished bakes went back to the queue and were done on the large node 9.3 minutes later. Without that
action the run would have waited longer or met the 45-minute limit of a bake.

## Blind votes between films

### Method

The delivered films of one brief were compared pair by pair, by tools that are not part of this release.

- **Pictures.** From each film, at fixed shares of its length: four whole frames as delivered (stills), the
  same frames with every pixel repeated 2 x 2 (tiles), three consecutive frames side by side at three moments
  (strips), and eight frames spread over the shot on one sheet. All under neutral names, without metadata.
- **Pairs.** Every film against every other film of the brief, for each kind of picture, plus one identical
  control per film and kind (the same picture on both sides).
- **Seats.** Each pair was read by 3 Codex seats and 2 Claude seats, each in both left-right orders: 10 ballots
  a pair. A seat is one fresh session that sees the two pictures, the brief's own words for the shot and a
  fixed schema, and nothing else.
- **Questions.** Which is more like real camera footage; shapes and build; materials and surfaces; light and
  shadow; lens and focus; motion over time (strips only); which has the worse giveaway fault. Tie is allowed.
- **Score.** A film's share is its part of the points in its ballots: a named film gets the point, a tie gives
  half to each.

Ballots: clock 880, arm 3,680 (eight films), operator 880, steam 200; none without an answer.

**Controls.** On identical pairs, Claude seats named a side in 0 of 288 ballots. Codex seats named a side in
28 of 432, 19 of them in the clock comparison (13 on the 2 x tiles), 3 each in the arm, operator and steam
comparisons. Every pair was read in both left-right orders, so a side preference of a seat does not favour a
film.

### Outcomes: "more like real camera footage", share against all other films of the brief

| Clock (4 films) | `f6` | `a` | `c` | `b` |
|---|---:|---:|---:|---:|
| all seats | 2 % | 46 % | 57 % | 95 % |
| Codex seats | 0 % | 56 % | 53 % | 91 % |
| Claude seats | 6 % | 31 % | 63 % | 100 % |

| Arm (8 films) | `f6` | `c` | `c2` | `y` | `y2` | `z` | `z2` | `x` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| all seats | 1 % | 60 % | 30 % | 27 % | 78 % | 80 % | 65 % | 59 % |

| Operator (4 films) | `off` | `off2` | `on` | `on2` |
|---|---:|---:|---:|---:|
| all seats | 56 % | 90 % | 7 % | 47 % |

| Steam (2 films) | `off` | `on2` |
|---|---:|---:|
| all seats | 81 % | 19 % |

Direct pairs on the whole-frame stills, 40 ballots each:

| Pair | What differs | Result |
|---|---|---|
| clock `b` : `c` | three options | 100 : 0 |
| clock `c` : `a` | nothing intended (two controls, neighbouring trees) | 65 : 35 |
| arm `c` : `c2` | nothing (byte-identical config) | 85 : 15 |
| arm `y` : `y2` | nothing | 5 : 95 |
| arm `z` : `z2` | nothing | 78 : 22 |
| arm `y` : `c`, then `y2` : `c2` | six options | 8 : 92, then 100 : 0 |
| operator `off` : `off2` | nothing | 40 : 60 |
| operator `on` : `on2` | nothing | 15 : 85 |
| operator `off` : `on`, `off2` : `on2` | `figure_kit` | 80 : 20, 92 : 8 |

## What the data shows

1. **Two runs of the same configuration differ more than configurations do.** Equal runs were preferred 85 : 15,
   5 : 95 and 78 : 22 against each other, with identical controls that did not name a side, so the films differ
   and the seats are not the noise. The first arm group read as "`y` is worse than the control" (8 : 92); the
   repeat read the opposite (100 : 0).
2. **So a single on/off comparison does not prove a gain in picture quality**, and it does not prove harm
   either. No option on this page is shown to improve the picture by comparing delivered films. Clock `b`'s lead
   over `c` (100 : 0 on stills) is larger than the noise seen elsewhere, and it is still one run against one.
3. **The difference is made upstream.** The two arm controls had the same packages, hero and shot type, and two
   different plans from their leads: camera 26 cm apart, a larger arm in another place, 11 against 19 planned
   events. Everything after it amplified that. The lead is the one step that is made once and not chosen
   between.
4. **Time is stable**, so statements about time on this page can be relied on where statements about picture
   quality cannot.
5. **What an option did inside a run replicates**, and this is the level at which the options can be judged
   today (next section).

## Mechanisms: what each option did inside the runs

Supported by evidence inside a run:

- **`hard_versions` (several versions of a hard package, one chosen blind).** Clock `b` and arm `x`: three hard
  packages each, three versions each (two Codex, one Claude), 17 of 18 versions usable. In 4 of the 6 packages
  the elected version was not the one that would have been used by default. All 12 identical-control ballots of
  these elections answered tie. The versions are made side by side: stage `4-shots` took 26.4 minutes against
  27.4 in the control (clock). Cost: 10 to 20 % more Codex input. This is the one mechanism here that shows its
  effect inside a single run, because the alternatives share everything upstream and a blind vote picks one.
- **`lock_queue` (the pictures of a lock shared with idle farm GPUs).** Locks took 1.4 to 2.9 minutes against
  3.9 to 4.0 (clock) and 4.8 to 5.7 against 8.4 to 11.2 (arm); the 240 final frames were rendered while the fix
  ran, so `6-farm` took 0.1 minutes. End to end little was saved in the arm scene, because the last stage waits
  for the sound session.
- **`medium_repairs`.** The scene that failed without it was delivered with it, by one repair session (above).

Worked as built, without a visible effect on the film:

- **`owner_rounds`.** Clock `b`: 14 findings collected, two packages reopened, 3 findings cured, 2 not, 3
  could not be confirmed; because one could not be confirmed, the whole round was discarded (15.9 minutes).
  Arm `x`: three packages reopened, then the round was discarded by a seam with `compose` (17.8 minutes); that
  seam is fixed in this release and has not had a real run since.
- **`compose`.** Ten relations declared, none failed in five measurements. 286 to 829 findings were all
  interpenetrations inside one package (median 1.5 mm), judged "as intended" in bulk. Stage `2-build` took 45.0
  minutes against 25.8 because its shards ran on a small CPU node.
- **`frame_tiles`.** One Claude seat (58 seconds, $0.22) raised 4 points on the whole frame, each answered by
  the fix author; in the repeat it raised 1.
- **`asset_supply`.** 10 requests in two runs, 9 answered, 7 items in the delivered films.
- **`sim_cands` 2 with `motion_review`.** Both runs elected the simulation that would have been used anyway;
  the second candidate cost 13 to 14 minutes of session and $5 to $6.
- **`time_preview_min`.** No finding before publication in either run; 6.5 and 7.9 minutes on the critical
  path; findings on farm frames arrived after publication.

Worked against its purpose, or did nothing:

- **`outcome_notes`.** Replaced the 14-question checklist, which raised 9 and 8 findings in the two controls,
  with 7 questions that raised none in either run.
- **`asset_scout`.** 51 library candidates offered in two runs, 1 used.
- **`texture_check`, `texel_check`.** No finding, or every surface flagged alike, at 960 x 540.
- **`figure_kit`.** The figure, the grip solver and the contact check came from the operator kit, which was on
  in all four runs. The option added a card, a planning paragraph and a reach check at hand-in that passed at
  once in both runs. In both pairs the film without it was preferred (table above); authors who had the card
  built less of the figure (no ears, no hair, no second layer of performance). The cause is not established.
- **`medium`.** See [LIMITATIONS](LIMITATIONS.md), "Picture".

Not used in a real run: `photo_floor`, `sound_library`, `asset_ledger`, `profile`, `accept_off`, and the
operator commands `redo.py --from 5-fix`, `drivers/take.py --locks --only`, `drivers/second.py`.

## Tests behind these trees

| Tree | Tests run | Passed | Not passed |
|---|---:|---:|---|
| `rc4` | 467 | 465 | `pool_hold`, `pool_records` (they assume a node without a GPU; they fail on the unchanged baseline too) |
| `rc4` + two fixes | 471 | 469 | the same two |
| earlier tidy-up (imported modules in six folders) | 470 | 468 | the same two |
| release candidate before the layout change (2026-12-24) | 477 | 474 | the same two, and `launch_start` (a test that looks for a line the release changed). `real_restart` is counted as passed: stopped at its limit of 900 s in the suite run, it passed when run again with a longer limit; see "Checks of the release candidate before the layout change" |

Dry starts (the real start path with stand-in sessions, up to the opening of the farm) passed in five
configurations on `rc4` and on the earlier tidy-up, in two configurations after the two fixes, and in two
configurations on the release candidate before the layout change.

## Showcase films

Three films are shown with this repository. None of them was made with this release, and none of them is the
product of one unattended run. This section says, for each, which earlier install made it, what was done by
hand, and what a reproduction would need. The numbers come from the run records of those installs.

Read this first:

- **"By hand"** means: done by the operator, or by a supervising model session outside the harness, and not by
  the scheduler. Holds, stops, edited files, redos and renders outside a run are all listed.
- **"Not established"** means the records are silent. Nothing here is filled in by guessing.
- Times are the cluster's local time (UTC-8), dates are in December 2026.
- All three films need assets that are not part of this repository. They cannot be reproduced from this
  repository alone, and model sessions are not repeatable: a second run gives other pictures.
- The commit ids are those of the development history at the time. <!-- VERIFY: do these ids resolve in the published history? -->
- Film links: TODO(owner): link or remove each film; for the rally and Apollo films also say which of the two masters is shown.

| | Rally take in rain | Apollo 11, launch to landing | Concorde and the 1973 eclipse |
|---|---|---|---|
| Result | 1 shot, 960 frames, 40 s, 3840×2160 | 10 scenes, 48 clips, 5,001 frames, 208.4 s (first master) | 44 clips, 4,529 frames, 188.7 s (revision of an earlier film) |
| Install (commit, frozen) | `eaa717dbd0e8`, 12-21 20:55 | `5bcd4ee23171`, 12-20 18:09 | `fe832d3eaa95`, 12-21 00:13, then `ab6cb6714ccf`, 12-21 04:37 |
| Start to finish | 1,917.0 min, of which 1,080.0 in the stages kept | 899.2 min, of which 152.6 paused | 207.2 min + 134.7 min for the two passes; the film they revise took 825.9 min |
| Model sessions | 553 (306 Claude, 247 Codex), 47 at once | 10,006 (3,622 Claude, 6,384 Codex), 144 at once | 958 (924 Claude, 34 Codex), 55 at once; repair pass 217 |
| GPUs at once | limit 64 (see below) | 64 | 61 (limit 64) |
| GPU hours, rendering / allocated | 91.3 / about 360 (not recorded, summed) | 58.5 / 372.1 | 26.5 / 90.1; repair pass 4.9 / 26.1 |
| Stopped or held by hand | 2 holds (477 and 25 min), 3 stops | 1 pause (152.6 min), 1 stop | 2 holds, 2 stops |
| Redone by hand | stage `4-shots` twice | stage `3-edit` once | stage `5-revise` twice in the repair pass |
| Files edited by hand | set corrected twice (45 and 41 files), config, brief, one stage record | none in the first master | plan, captions, configs, one author file, one lanes record |
| Second master made outside the harness | yes | yes (5,578 frames, 232.4 s) | sound track laid on by hand (4,486 frames) |

### Rally: a 40-second take in rain

**Made with** an install of commit `eaa717dbd0e8`, frozen on 12-21 at 20:55:51. One scene, one shot, 960 frames
at 3840×2160.

**Day by day**

- **12-21.** Start 20:56. Stages `1-lead` 56.0 min, `2-build` 119.1 min, `3-look` 44.3 min (ends 12-22 00:36).
- **12-22.** 00:27: all model sessions held by hand on the operator's order; the hold lasts 477 minutes.
  07:44: pool stopped by hand. 07:57: the set (scene code, camera, world, course, simulation and its data,
  contract) is corrected outside the scheduler and 45 files are copied into the run; stage `4-shots` is redone
  by hand (`redo.py --from 4-shots`). 08:24: holds lifted. 13:02: stage 4 stops after 279.75 minutes with
  "shot S1 needs 2 successful authors, got []". 13:48: second correction by hand (41 files) and second redo of
  `4-shots`; a second hold by hand of 25 minutes. 14:13 to 15:48: an automatic hold of 94 minutes while the
  Claude login is unusable. 21:34: stage 4 done (441.6 minutes for the take that was kept).
- **12-23.** Stage `5-fix` runs 301.1 minutes to 02:35; the judges do not keep its repair. 02:36: the farm gate
  (`farm_hold`) stops the run as configured; opened by hand at 02:42. `6-farm` 112.9 minutes: 960 frames,
  98 workers on 16 nodes, 91.33 GPU hours of rendering, 342.5 s a frame. `6b-qc` 4.1, `7-film` 0.9 minutes.
  The scene is finished at 04:53:46, 1,917.0 minutes after the start. The stages that were kept add up to
  1,080.0 minutes; the other 837 are holds, hand work, the discarded take and waits.

**By hand, in full**

1. Two holds on all sessions (477 and 25 minutes), opened and lifted by hand.
2. The set was corrected outside the scheduler by the supervising session and helper sessions and copied into
   the run twice (45 files, then 41). The film's simulation data comes from this side work. The earlier versions
   were kept.
3. Stage `4-shots` was redone twice (`redo.py`).
4. One stage record (`3-look`) was edited twice; findings of the operator were entered into the run's ledger.
5. `config.json` was edited after the start (`reel_min` 75 to 120). The brief was extended after the start.
6. The pool was stopped three times and the supply started again twice with the same options.
7. The farm gate was opened by hand (`gate.py --resume`).
8. Not done: `restart.sh` was not used, and no gate was overridden for the scheduler's own film.

**Two masters.** The scheduler's own film is unchanged. A second master was rendered and cut by hand, outside
the run, from the repair that the judges had refused; the supervising session's report recommends that one.
Which of the two is shown: not established (TODO(owner)).

**To reproduce**

- Settings: mode `team`, authors Claude (`claude-fable-5-2`, effort `xhigh`), other seats Codex
  (`gpt-6.3-astra`; effort not established), three shot candidates, two simulation candidates, `time_scale` 2.0,
  budget 480 s a frame, `assets`, `data`, `proof`, `farm_hold`, research off, a reference pack given.
- Supply: at most 56 farm GPUs in 16 jobs, 8 session jobs, 64 GPUs in all. The supervising session's notes say
  the limit was later raised to 128 and to 192; the pool's own records do not show it.
- Work: 614 tasks (306 Claude sessions, 247 Codex sessions, 61 code tasks); the take that was kept used 375.
- Usage counted by the harness for the kept take: 1,171 M Claude input tokens ($974.98) and 18.31 M Codex input
  tokens; Claude work worth $318.81 was set aside by the second redo. Not counted: the supervising session and
  the sessions that corrected the set (about 772 M Codex input tokens).
- GPU hours: 91.33 rendering. Allocated hours are not recorded; summing the supply's node records gives about
  360 to the end of the scene and about 464 over the pool's life. The second master (about 111 more) and the
  test renders of the corrections are outside these sums.
- It needs assets that are not part of this repository.
- A rerun of the settings alone gives the first take, which the operator rejected. This film also needs the two
  corrections by hand.
- Left open at delivery: 12 findings; the proof arrived after the film.

### Apollo 11: launch to landing

**Made with** an install of commit `5bcd4ee23171`, frozen on 12-20 at 18:09:19 (first master). A second,
repaired master was put together the same day from four more pools on four later commits and from work by hand.

**Day by day, first master**

- **12-20.** The brief, the settings and the supply options are prepared by hand. 18:26: the film run starts.
  `0-ref` 29.9 min, `0-music` 0.1 min, `1-show` 81.4 min (to 20:17), then `2-scenes` with ten scene runs.
  22:49: the operator has the pool paused by hand: holds on both kinds of session, 9 jobs cancelled.
- **12-21.** 01:21: resumed by hand after 152.6 minutes; 157 Codex sessions have to be made again ($788.53).
  08:05: scenes done (708.1 minutes). 08:20: the first edit (49 clips) is blocked: "edit sources changed".
  08:22: resumed, blocked again at 08:26. 08:32: stage `3-edit` redone by hand (`redo.py`); the second edit
  (48 clips) takes 13.1 minutes, `3-cut` 35.2 minutes. 09:25:31: film finished, 899.2 minutes after the start
  (746.6 without the pause). 09:26: pool stopped by hand.

For this master: no setting was edited after the start, no scene was blocked, no gate was overridden, and the
film was not cut again outside the harness. Whether the Claude login was renewed by hand during the run: not
established.

**The repaired master (12-21, 11:14 to 19:46)**

- A revision pool (commit `ab6cb6714ccf`) remade parts of two scenes and tried a credits scene. Its settings
  were edited after the start, the credits scene was set to failed by hand, and its cut was not used.
- A pool for a new launch (commit `b92548329af4`) was stopped after 7 minutes. Its successor (commit
  `08fb8897c203`) remade the launch as five new scenes: `1-show` 75.4, `2-scenes` 327.5, `3-edit` 8.3 minutes.
  It was blocked after its edit and never cut by its own driver; its supply was started four times, three
  times with changed options.
- A credits pool (commit `4802f0a25c1b`) was blocked at a lock.
- Two gates were overridden by hand: a candidate that the judges had rejected was rendered by hand and put
  into the film, and the credits were rendered by hand with one check removed.
- One caption was printed by hand, the sound track was edited by hand, the launch was cut with
  `tools/recut.py`, and the film was joined by a script that is not in this repository.
- Result: 5,578 frames, 232.4 s. One run of the harness cannot reproduce it.

Which master is shown: not established (TODO(owner)).

**To reproduce the first master**

- Settings: ten scene runs in waves of 5; per scene at most 6 shots and 600 frames, three shot candidates,
  `look_pass`, `assets`; film options `research`, `free`, `editor`, `people`, `timeline`, `nolimit`,
  `time_scale` 2.0, `cut_judges` 10, design `onpicture`.
- Supply: `--max-sess 8 --farm-gpus 56 --max-farm 16 --max-gpus 64 --farm-minutes 12 --fresh 60`.
- Models: Codex `gpt-6.3-astra` at effort `ultra` for production seats and `medium` for review seats; Claude
  `claude-fable-5-2`.
- Work: 10,006 model sessions (6,384 Codex, 3,622 Claude), 375.2 session hours, 144 at once.
- Tokens: 15,694.9 M input (15,413.0 M cached), 34.34 M output. Counted request by request at list prices by
  the supervising session: $10,084.44 (Codex $9,529.01, Claude $555.43). The repair cost about $4,520 more.
- GPUs: 61 node jobs, at most 64 GPUs at once, 58.5 GPU hours of rendering (5,148 frames), 372.1 allocated.
- It needs assets that are not part of this repository. Its reference pack was collected from the web by stage
  `0-ref`, which is not repeatable.

### Concorde chasing the eclipse of 1973

This film is a **revision**, not a film made from a brief in one run.

**The chain**

| Step | Install | When | Result |
|---|---|---|---|
| Original film | an earlier generation of the harness: a working folder without a commit id, with program files changed during the run | 12-19 12:39 to 12-20 02:25 | 825.9 min, including a stop by hand of 2 h 49 min; 42 clips, 4,473 frames, 186.4 s |
| Revision passes 1 and 2 | commits `5bcd4ee23171` and `98a0e58da807` | 12-20 18:47 to 23:26 | rejected by the operator; pass 2 was stopped by hand before its edit; nothing of them is in the film |
| Revision pass 3 | commit `fe832d3eaa95`, frozen 12-21 00:13:53 | 12-21 00:14 to 03:47 | adopts the original; 207.2 min; 24 shots revised, 3 noted and left, 2 sequences; 44 clips, 4,529 frames, 188.7 s |
| Repair pass | commit `ab6cb6714ccf`, frozen 12-21 04:37:54 | 12-21 04:38 to 06:55 | adopts pass 3; 134.7 min; 2 shots revised, 1 noted and left, 1 sequence |

**By hand in pass 3**

1. Codex sessions were held by hand from 00:14 to 00:51: the operator had decided that every session of this
   pool is a Claude session (`no_codex`).
2. A pause point was set by hand after the plan, and lifted at 00:31. During it the plan was edited by hand:
   the revision director's scheme for the words (1,734 characters) had been dropped by a 1,500-character limit
   and was shortened to 1,483; three captions were moved or shortened.
3. 00:35: the supply was started again with `--max-sess 5` instead of 3.
4. About 00:51: the film run's `config.json` was edited after the start (`no_codex` true to false). From then
   on the film run's own judges used Codex; the scene runs did not.
5. 02:14: a preview was put together by hand.
6. 03:05 to 03:12: a sound track was laid on by hand with `tools/recut.py`. The cut points were moved to its
   beat, which shortened the film from 4,529 to 4,486 frames (186.92 s).

Not by hand: the scheduler changed its term twice (a node's time ran out; a lease was lost), and the cut stage
ran twice because of it (41.0 minutes in all).

**By hand in the repair pass**

1. 04:51 to 04:53: both kinds of session held while `no_codex` was corrected in three scene runs; their
   schedulers were ended and started again.
2. 05:22: one scene blocked ("shot S1 needs 1 successful authors, got []"). One line was added by hand to an
   author's file and the run was resumed with `gate.py --resume` at 05:28.
3. 05:44: `fix_keep` changed from 0.9 to 0.8 in one scene and `redo.py --from 5-revise` (a count rule had
   refused a correct repair).
4. 05:52: a revision that had been kept was withdrawn by hand and the scene redone from `5-revise`.
5. 06:22: one lanes record was edited so that two captions are the frames of pass 3 again.
6. The sound track was laid on by hand again; the pool was stopped by hand at 07:09.

**To reproduce**

- Settings of pass 3: `no_codex`, `revise_model` Claude, authors at effort `xhigh`, `revise_rounds` 2,
  `fix_cands` 1 to 3, `cut_judges` 10, `time_scale` 1.0, `assets`, `people`, `archive`, design `full`.
- Supply of pass 3: `--max-sess 3` (5 from 00:35) `--farm-gpus 56 --max-farm 14 --max-gpus 64 --farm-minutes 12
  --fresh 60 --max-cpu 4 --max-claude 24`.
- Models: Claude `claude-fable-5-2`; Codex `gpt-6.3-astra` (effort of the 34 judge sessions not established).
- Pass 3, from the event log: 958 model sessions (924 Claude, 34 Codex; all 34 are judges of the whole film),
  55 at once, 36.0 session hours; Claude 480.47 M input tokens (462.52 M read from cache), 5.42 M output,
  $627.68; 4,642 frames rendered in 26.5 GPU hours, 90.1 GPU hours allocated on 16 GPU nodes, at most 61 GPUs
  at once. The pool report of that install was written before the cut ended and counts less (909 sessions).
- Repair pass: 217 model sessions (136 Codex, 81 Claude), 4.9 GPU hours of rendering, 26.1 allocated.
- All four revision pools, as summed by the supervising session: about $1,849 and 180.7 allocated GPU hours
  (about 60 rendering). The Codex part of that sum is an estimate at list prices.
- The original film's sessions, tokens, cost and GPU hours are not recorded, so the cost of the whole chain
  cannot be stated.
- It needs assets that are not part of this repository, and it needs the delivered original film's run folders,
  which no release of the harness can make again.

**Known about the picture.** One shot of a hand passed the votes but not the close look (2 of 6 in pass 3,
4 of 6 after the repair). The flames in cruise and in totality are not historical; they were asked for.

**Not established.** Which file is shown (pass 3 or the repair pass, with or without the sound track); the
original film's install as a commit; who wrote the briefs of passes 1 and 2.
