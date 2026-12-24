# The short-scene trial

The first run of this install with real sessions: one short scene, made the way a production scene is made.
Nothing here has been started. Starting it spends Codex and Fable quota and GPU hours, so it needs the owner's
go-ahead for this trial; everything up to that point (the tests, the dry start, the rehearsal) spends nothing.

    I=ROOT/exp/v4                                  # this checkout (the install); ROOT is the folder that holds exp/

What belongs to the cluster (the Slurm account and partitions, Blender, ffmpeg, the model CLIs and their logins) is
read from the site file (`site.json` at the root of the checkout, or the file `C2V_SITE` names; `docs/SITE.md`).

## 1. What is run

| file | what |
|---|---|
| `trials/scenes/tidepool.md` | the brief: a rock pool at low tide, a child's fingertip touches the water. About 5 s. Water, living things and a hand: none of the archived films has them, and the hand at the surface is the kind of element the close look is for. |
| `trials/short_a.json` | the scene with the production recipe of round 3 (`booth`), cut to 3 shots, 120 frames and at most 8 packages. Plan review and the four pilots are named as `report` and the quality check as on (all three only report); every optional tool stays at its default, off. |
| `trials/short_b.json` | the same, plus what is to be compared: `reuse_set`, and `handle` 8 (8 frames more before and after each shot on the farm). |
| `trials/supply.opts` | the limits of the supply for the trial: session nodes of 4 hours (one interactive, one batch), 2 session jobs, 24 GPUs in 6 jobs for frames, 40 GPUs in all. |

The recipe, unchanged from `booth`: three camera proposals (`dp`), three candidates per shot, two surface and two
motion passes, the finish pass, research before the lead, the second hero version by Claude, `r2_min` 18 and
`shot_min` 24 minutes, 4K, the same budgets per frame. A film's `wave` (scenes at a time) is not part of a single
scene and stays 5 for films; the trial is no test of how much runs at once. One thing differs from `booth` without
a key: motion blur is on by default now (`shutter` 0.5), so frames take longer to render (section 6).

Not in the configs: `film_look` (the optional look path) and `closeup_hand`, until their packages say they are to be
compared, and the design lane keys (gfx), whose code is not merged (a key nothing reads is refused by `pool/mkrun.py`).
See section 7.

## 2. Before the start (costs nothing)

    $I/tools/job.sh $I/tests/ck.sh $I ck           # every test, in the sandbox; read exp/v4ck/ck-JOBID/log/cmd.out
    $I/tools/job.sh $I/tools/drystart_job.sh $I 40 # the dry start; the last line of JOB_LOGS/dry-JOBID.out says PASS
    $I/trials/start.sh rehearsal b --dry           # the commands of section 3 against a stand-in cluster, empty homes
    SUPPLY_DRY=1 $I/tools/launch.sh $I/../v4runs/rehearsal stop

`tools/job.sh` submits a job script with the account and the CPU partitions of the site file (`slurm.account`,
`slurm.cpu_partitions`); JOB_LOGS is its `slurm.job_logs`.

The rehearsal leaves its pool (`exp/v4runs/rehearsal`) and its copy of the install (`exp/v4.rehearsal`, 9 MB)
behind; nothing removes them, and a name can be used once.

The install must be a clean git checkout: a pool runs from a copy of the commit (`git archive HEAD`), kept beside
the install as `exp/v4.NAME`, so uncommitted work would not be in it and `init` refuses.

## 3. Start

One command makes the pool `exp/v4runs/t1`, freezes the install, checks what a start needs, makes the run and
prints the estimate. Without `--go` it stops there:

    $I/trials/start.sh t1 b                        # run tide_b; `ab` makes tide_a and tide_b in the same pool

and prints the one command that is left. With the go-ahead, either that command or the whole thing at once:

    $I/trials/start.sh t1 b --go

What it does, step by step (`P=$I/../v4runs/t1`):

    $I/tools/launch.sh $P init                     # exp/v4.t1 = the committed install; $P/install points at it
    $I/tools/launch.sh $P check                    # logins long enough, home space, library, Blender, CLIs; starts nothing
    $I/tools/launch.sh $P scene tide_b $P/install/trials/short_b.json
    $I/tools/launch.sh $P supply $(cat $P/install/trials/supply.opts)

`check` must say `ok` on every line: the Codex login valid for 8 more hours (each home of the run gets a copy with
the refresh token blanked), the Claude login for an hour, 1 GB free in home. The supply is one light process on
the login node; it orders nodes, and the notes to the owner go out from it.

## 4. Watch, hold, resume, stop

    $I/tools/launch.sh $P status                   # nodes, orders, runs (and which waits for a person), holds, last alarms
    tail -f $P/supply.out                          # every order and why
    tail -f $P/tide_b/sched.log                    # the scene, stage by stage
    cat $P/alarm.log
    python3 $P/install/records.py $P/tide_b summary

    $I/tools/launch.sh $P pause codex "why"        # no new Codex session starts; nothing is written off (also: claude)
    $I/tools/launch.sh $P go codex                 # lift it
    $I/tools/launch.sh $P resume $P/tide_b         # after a run stopped to wait: do what $P/tide_b/blocked.json says, then this
    $I/tools/launch.sh $P stop                     # no new node, jobs cancelled, running tasks go back to the queue

Tools that act on a run are taken from the pool's own install, because the run is pinned to it:
`$P/install/restart.sh $P/tide_b` (start the scheduler again), `python3 $P/install/redo.py ...` (take a scene back
to a stage), `python3 $P/install/gate.py $P/tide_b` (what a waiting run waits for).

A hold opens by itself when an account refuses work (spend cap, login ended, sessions that end without a step of
work); the owner is told, a probe asks the account again, and the hold closes when it answers. That is not a
failure of the trial; a cap is never worked around. To go on after a stop: move `$P/stop.flag` aside and start
the supply again; the runs continue where they were. Nothing is deleted by any of these commands.

## 5. What is measured, and against what

The baseline is the scene `booth` of round 3: the same recipe on the install before
this change, 6 shots, 720 frames, no void work. Comparisons are per shot, per session or per call, never totals.

| question | where it is read | baseline (`booth`) |
|---|---|---|
| Does a scene go from start to film without a hand? | `sched.log`, `alarm.log`, scheduler terms in `lease/`, `blocked.json` never written | 1 term, no alarm |
| Minutes per stage; stages ended by the clock | `stage` events (`records.py RUN summary`), `report.py RUN` | 12.0 / 15.4 / 34.5 / 8.8 / 41.9 / 18.1 / 9.4 / 11.0 / 0.5 min (0-ref to 7-film) |
| Tokens per session of each role; cost per judge call | `usage.py RUN --out`, next to `trials/baseline_booth.json` | builder 20.3 M, round 2 16.2 M, shot 21.2 M, fix 9.9 M input per session; a Claude judge call $0.16 to $0.25 (pictures by Read) |
| Void work: redone, replaced, without result, earlier tries | `usage.py` (kept and void apart), `retry`, `refused`, `lost`, `requeue` events | none |
| Ballots: asked again, without answer, pictures delivered | `sched.log` ("judges without an answer"), `log/sent.json` receipts | 154 of 1,856 ballots of nine scenes answered before seeing the pictures (the fault the inline judge removes) |
| Pairs not sent because the pictures are the same; control twins | `identical` events, the control records of `common/ask.py` | new: no baseline |
| Farm: forecast against what the frames took; wall time against the 12 min target; duplicates | `farm_forecast.json`, `farm_need.json`, `report.json` farm block | 41.9 s per frame (22 to 120 by shot), 10.9 min, no duplicate |
| What the report-only steps said, and whether it was right | `plan/PLANREVIEW.md`, `pilots.json` (each item `confirmed: null` until looked at) | new: no baseline |
| `reuse_set` (run b): builds not repeated, minutes of 4-shots | `sched.log` of tide_b, the code tasks of 4-shots; against tide_a if both run, else against the stage minutes above | 41.9 min for 4-shots with every set built |
| Holds and waits | `hold` events, `POOL/events.jsonl` | none |
| The picture | the film, by eye, by the owner | the six films of round 3 |

Reading the usage of a run opens gigabytes of session logs: do it in a job (`usage.py --procs N` on a compute
node), not on the login node.

Run b alone answers every row but the pair comparison of `reuse_set`, and that one is weak anyway: two runs of
the same brief differ by more than a reused build saves, while the reuse itself shows in tide_b's own log.
Recommended: b alone.

## 6. What it will use

`python3 trials/estimate.py trials/short_b.json` scales each role of `booth` by the number its sessions grow
with. The baseline per role is `trials/baseline_booth.json`, made by `usage.py` from the session records.

`booth`: 1.143 billion Codex input tokens (98.3 % cached), 2.26 million output, Fable $92.09, frames 8.37 GPU h.

| role | grows with | here / `booth` | `booth` M input | here M input | `booth` Fable $ | here Fable $ |
|---|---|---|---|---|---|---|
| lead | one | 1/1 | 7.6 | 7.6 | | |
| research | on or off | 1/1 | 61.9 | 61.9 | 8.47 | 8.47 |
| builder | packages | 8/13 | 263.7 | 162.3 | | |
| hero, second version | one | 1/1 | | | 4.30 | 4.30 |
| round 2 | packages | 8/13 | 210.0 | 129.2 | | |
| lighting | one | 1/1 | 43.8 | 43.8 | | |
| camera | proposals | 3/3 | 47.6 | 47.6 | 4.56 | 4.56 |
| surface and motion pass | passes | 2/2 | 41.9 | 41.9 | 5.35 | 5.35 |
| integrator, sound | one | 1/1 | 16.2 | 16.2 | | |
| shot | shots x candidates | 9/18 | 382.3 | 191.2 | | |
| fix | shots | 3/6 | 59.4 | 29.7 | | |
| critic, checklists | shots (x candidates) | 1/2 | 0.4 | 0.2 | 12.44 | 6.22 |
| judges, nine kinds | shots x pairs | 1/2 (hero 1/1) | 8.1 | 4.1 | 56.97 | 15.04 |
| **sum** | | | **1,142.8** | **735.6** | **92.09** | **43.94** |

- Judges: half the calls of `booth` (3 shots of 6), and each call at 0.52 of its price, because a Claude judge now
  gets its pictures inside its message ($0.109 against $0.209 a call in the judge smoke test).
- The steps `booth` did not have (cold reading of the plan, close looks, control twins): + 2 % Codex and + 15 %
  of the judge cost. This is an allowance, not a measurement; the trial measures it.
- Codex: 735.6 M x 1.02 = **0.75 billion input tokens** (98.2 % cached), **1.50 million output**. At $8, $0.40
  (cached) and $40 per million, the prices of the cost report of 2026-12-19: 13.3 x 8 + 737 x 0.40 + 1.50 x 40
  = **$462**.
- Fable: 43.94 + 0.15 x 15.04 = **$46**.
- Time: the stages before the farm took 140 min in `booth` and run on the same session clocks here; farm and film
  add 5 to 30 min, the close looks at most 10: **2.4 to 3.0 h**.
- GPU, frames: 168 frames (120, and the handle of 8 on both sides of 3 shots) x 42 s (the mean of `booth`; its
  shots 22 to 120 s) x 2.7 for motion blur (the factor measured in `kit/AGENTS.md`; `booth` had blur only where an
  author set it) = 5.3 GPU h (1.0 to 15.1); run a, without the handle: 3.8 (0.7 to 10.8). Water that refracts is at
  the slow end.
- GPU, sessions: `booth` peaked at 42 sessions; about 22 here, which one node of 8 GPUs holds (6 sessions per
  GPU): 8 x 2.3 h = 19 GPU h, 45 if the supply orders a second node ahead of the peak.
- GPU in all: **20 to 63 GPU h**, $65 to $206 at $3.29. The limits of `trials/supply.opts` are hard: 2 session
  jobs and 40 GPUs in all, whatever the runs ask for.

| | Codex input | Codex at list price | Fable | GPU h | wall |
|---|---|---|---|---|---|
| run b alone (recommended) | 0.75 billion | $462 | $46 | 20 to 63 | 2.4 to 3.0 h |
| runs a and b in one pool, at the same time | 1.50 billion | $923 | $92 | 39 to 73 | 2.4 to 3.2 h |
| `booth`, for scale | 1.14 billion | $694 | $92 | | 2.5 h |

The lead chooses up to eight packages. With five packages, the estimate for run b is 0.64 billion input tokens and $397.

## 7. To refresh when the other packages are merged

Done on this branch for master as of b64234c (tally, review and its second round, blur and its second round,
farm orders, kits, the close-up kit): 13 new settings taken into `docs/CONFIG.md` with their meaning, the quality
check named in the trial configs, motion blur and the wider farm in the estimate and in `trials/supply.opts`. The
close-up kit needs nothing in the trial configs: its contact locking and performance layers are offered to the
sessions of a shot whose contract tags a `hand`, `body` or `contact` element (the trial scene has a fingertip, so
the lead may tag one), and its rigged hand stays off (`closeup_hand`, which also needs `assets`) until its package
says it has passed its judged check. Master as of 54a6248 (the plan review and the pilots wired into the scene,
the optional look path) is merged here too, with its 6 settings: the trial configs name `plan_review` and `pilots`
already, and `look` stays out of them until its package says it is to be compared (it adds EXR frames to the farm
and one pass before the film). Master as of da4a156 (the farm priced from measured frames, the forecast, handles)
is merged as well: `handle` is in run b and in the estimate. For each later merge (gfx; the look and the rigged
hand when they are to be compared):

1. `python3 configref.py` in the install names the settings that are new; `python3 configref.py --update` adds
   their rows; write the meaning and the "since" of the rows that say "(not described yet)" in `docs/CONFIG.md`.
   Until then `tests/more/launch_config.py` fails and names the keys, and `pool/mkrun.py` takes the new keys already
   (it asks the code, not the reference). A switch an optional kit declares in its `kit.json` is found too.
2. Add to `trials/short_b.json` what its package declares ready to be compared, and
   `python3 trials/estimate.py trials/short_b.json` again (it reads the config: handles add frames to the farm).
3. Run the launch tests and the dry start on the merged master (section 2).

## 8. What the dry start covers, and where it stops

`tools/drystart_job.sh` starts a pool on one CPU node by the same path as section 3: `launch.sh init` (frozen
copy), `launch.sh scene` (pool/mkrun.py, the pin, the check of the keys), `launch.sh supply`, a node started the way
Slurm starts one (a copy of `node/head.sh` in another folder, the install named in `PILOT_HOME`), the node agent with
its queue, the scheduler it hosts, the real sandbox (`node/box.sh`) around every session and every Blender task, the
kit's own build, preview, lock and finish programs, a gate that stops the scene to wait (`blocked.json`, the
alarm line, the node leaving, the supply ordering nothing), `launch.sh resume`, the supply ordering again, a
second node, the remaining stages up to the opening of the farm, the event file, and `launch.sh stop`.

It is not the real path in these points:

- sessions are `kit/fake.py`, not a model; no login is copied (`--no-auth`), no network is used. A stand-in
  Claude judge leaves no receipt of the pictures it was sent, so each one is asked a second time and then left out:
  the ballot path with receipts is covered by `tests/more/pool_judge.py` only;
- the GPUs are pretended (`PILOT_TEST_GPUS`), and Blender renders on the CPU at 480 x 270 through a copy of the
  kit with the CPU fallback of the tests;
- the supply's orders go to its stand-in cluster: that an order becomes a node is played by the job script;
- it ends when the farm opens: the node starts its farm workers, and they end at once (exit 4), because a worker
  loads the install's own kit and renders with CUDA only. The farm, the film of the scene, and everything of a
  film of several scenes (the showrunner, waves, the editor, the master) are not reached; the sandbox tests with
  stand-in tasks cover their logic, not their start.

In a 13-minute dry run on one 24-core CPU node, all 21 startup checks and 20 farm checks passed.
The run sent 329 sessions and 27
code tasks through the queue and sandbox. The scheduler ran on two nodes in succession, logged 1,434 events and
sent six orders to the stand-in cluster. No orders went to Slurm.
