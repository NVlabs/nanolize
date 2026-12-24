# Minimal: one complete film with real sessions, on one node of 4 GPUs

A film of one 4-second shot at 960 x 540, made the way a production scene is made: a lead plans it, builders make
the packages, lighting is voted on, a shot author films it, a fix session repairs what the review found, the farm
renders every frame, the quality check reads them, the film is encoded with its sound. Every stage of a team
scene is there; what is asked of each is the least the settings offer.

    examples/minimal/dry.sh                # costs nothing: this config with stand-in sessions on one GPU
    examples/minimal/start.sh marble       # costs nothing: makes the pool and the run, prints the estimate, stops
    examples/minimal/start.sh marble --go  # starts: model sessions and one 4-GPU job

Before the first `start.sh`, in a new root: `mkdir -p ROOT/assets` (for a checkout at `ROOT/exp/c2v`). This
example uses no asset library, but `tools/launch.sh POOL check` wants the folder to exist and stops with
`NOT OK library of external material ...` otherwise; an empty folder is enough. `start.sh` then says so and
makes no run; nothing creates the folder for you. `dry.sh` does not need it.

| File | What |
|---|---|
| `brief.md` | the brief: a glass marble rolls across a wooden desk and stops against a book. One take, no person |
| `minimal.json` | the config: what differs from the tree's defaults, and nothing else |
| `supply.opts` | the options of the supply: one session job of 4 GPUs, no farm job, no CPU job, 4 GPUs in all |
| `start.sh` | init, check, scene, the estimate; with `--go` the supply |
| `dry.sh` | a dry start of `minimal.json` with stand-in sessions on one GPU (the job of `examples/smoke`) |

`dry.sh`, measured on one 80 GB card: the scene had its film after 5 minutes, the job ended after 7. 39 stand-in
sessions and 9 code tasks ran; the stand-in's shot of 18 frames was rendered on the card at 960 x 540 and both
masters were read back; stage `6b-qc` ran. It leaves about 4,000 files and 1.2 GB in `OUT/minimal-dry-JOBID/`
(delete the folder once the verdict is read). What it shows: every key of `minimal.json` is taken, and a scene
with these settings goes through every stage on one GPU. What it cannot show: anything about real sessions.

## The config, key by key

| Key | Here | Default | Why |
|---|---|---|---|
| `scene` | `@INSTALL@/examples/minimal/brief.md` | `scenes/corner.md` | the brief; `@INSTALL@` is the pool's frozen copy |
| `res` | `[960, 540]` | `[3840, 2160]` | a sixteenth of the pixels: previews, locks and frames are that much cheaper |
| `max_shots`, `min_shots` | `1`, `1` | `3`, `3` | one shot |
| `frames_max`, `frames_total` | `96` | `192`, none | 4 seconds at most; under `take_from` (240), so the shot is no long take and has no reel |
| `frames_min` | `12` | `48` | the brief asks for the 96 frames; the floor is low only so that `dry.sh` can use this same file: the stand-in lead always plans a first shot of 18 frames, and a floor above 18 would stretch its plan but not its set, which stops the dry start in stage `1-lead` |
| `max_packages` | `3` | `14` | the lead splits the set into 2 or 3 packages: 2 or 3 builders and as many round-2 sessions |
| `shot_cands` | `1` | `2` | one author for the shot, no vote between candidates |
| `budget` | 20 s a frame for every size | 80 / 90 / 150 | what a lock aims at for a frame of this size |
| `view_s` | `20` | `40` | seconds of render time per preview picture |
| `lead_min`, `build_min`, `light_min`, `r2_min`, `shot_min`, `fix_min` | `12`, `18`, `18`, `10`, `25`, `12` | `17`, `28`, `34`, `16`, `22`, `10` | the session clocks of the 17 real runs of this round (one take at 960 x 540) |
| `set_min`, `lock_min` | `15`, `20` | `12`, `16` | the clocks of the set builds and of the locks in the same runs |
| `frame_first`, `selfcheck` | `true` | `false` | as in the same runs: the better frame decides a vote; authors look at their own pictures before they hand in |
| `claude_effort`, `review_effort` | `"high"` | the CLI's default | as in the same runs |
| `claude_topup` | `0` | `2` | no further pass for a Claude session that stops early |
| `pilots`, `plan_review` | `"off"` | `"report"` | the four pilots and the cold reading of the plan only report; off saves their judge calls and the wait for the close looks |
| `qc_act` | `"report"` | `"off"` | the scene waits (bounded) for the quality check of the farm's frames and writes down what it finds: stage `6b-qc` |

Left at their defaults, among others: `dp` 0, `surface` 0, `motion` 0, `look_pass` off, `research` off (no stage
`0-ref`), `owner_rounds` 0 (no stage `4-owner`), `hard_versions` 0, `sound` `"ambience"` (one sound session beside
the builders writes one track from the synopsis; it does not follow the picture, so the brief asks only
for the quiet of the room), `fable` on (Claude seats beside the Codex ones, and the second version of the hero package by
Claude), `assets` off (no library needed), the judges per comparison (2 Codex, 1 Claude).

Not smaller, on purpose: the session clocks. In those runs the author sessions used their clocks almost to the
last second (576 to 599 of 600 s), and a version handed in 0.92 s late was void. Shorter clocks are untested.

## The supply, capped at the GPUs given

    --sess-kind gpu4L:1 --alt-kind gpu4i --max-sess 1 --max-farm 0 --farm-gpus 0 --max-gpus 4 --no-cpu

- One session job of the kind `gpu4L` (4 GPUs; its partitions and its minutes are the site file's), a second
  kind of the same size in case the first does not start. `--max-sess 1`: never two at a time.
- `--max-farm 0 --farm-gpus 0`: no job for frames. The session node renders the 96 frames itself once its
  sessions have ended (a node gives the GPUs its sessions do not use to farm workers).
- `--no-cpu`: no CPU job. The session node also takes the judges, the reviewers and the scheduler.
- `--max-gpus 4`: the pool never holds more than 4 GPUs, whatever the runs ask for.

So the pool is one Slurm job, and its worst case is 4 GPUs for the minutes of that kind (in the template: 240,
16 GPU hours); the node leaves by itself when the scene has ended. If the job ends before the film (a queue that
gives a shorter node), the supply orders the next one and the scene goes on where it was.

**Fewer than 4 GPUs.** The session kinds of the tree are 4 and 8 GPUs; there is none of 1 or 2. `dry.sh` shows
that this config runs to its film on a single GPU with stand-in sessions (the stand-in's own scene: one shot of
18 frames), but a real run on 1 or 2 GPUs needs a session kind of that size, which this release does not have:
the number of GPUs of a kind is part of the programs (`pool/supply.py`), and the request of a kind in the site file
must ask for that number. With 4 GPUs, at most 16 to 24 sessions run at once, which is more
than this scene ever asks for.

## What it is expected to use

Nobody has run this config with real sessions yet; the numbers are worked out from the 17 real runs of this round
(one 10-second take at 960 x 540, 5 packages, the same session clocks, the same models), role by role.

| | Expected | From |
|---|---|---|
| wall time | 80 to 105 minutes | lead 12; builders 18, then the integrator 6 to 8; the lighting vote 1; the shot 25 and its lock 4 to 11; the fix 12 and its lock 3 to 8; 96 frames on 4 GPUs 2 to 5; the film 1 to 2; waits between them |
| author model, input tokens | 120 to 160 million, about 98 % of them cached | lead 5; 3 builders at 10 to 14; 3 round-2 sessions at 7; 2 lighting sessions, 19 to 31 together; integrator 6 to 9; shot and fix 32 to 39; sound 5 to 8 |
| author model, output tokens | 0.3 to 0.4 million | 0.43 to 0.48 million in the runs with 5 packages |
| Claude seats | 3 to 5 dollars | the second hero version 2.0 to 2.6; critic, checklist and the judges of lighting, hero and fix about 1.3; no close looks, no plan reader |
| at the list prices `trials/estimate.py` uses | about 75 to 105 dollars for the author model | 2 % of the input at 8 dollars a million, 98 % at 0.40, the output at 40 |
| GPU hours | 5 to 8 allocated (one node of 4 GPUs for the run); 0.3 to 0.8 of them render the frames | 96 frames at 10 to 30 s; hard limit 16 (see above) |
| session homes | at most 30 author and 80 judge sessions of Codex (`--hi 30 --med 80` in `start.sh`) | about 13 and 17 are expected |

`python3 trials/estimate.py examples/minimal/minimal.json` gives a second number, higher on purpose: 0.21 billion
input tokens, 7 dollars of Claude seats, 2.2 to 2.8 hours. It scales a 4K scene of an earlier round by the counts
of the config and knows neither the shorter clocks nor the smaller frame. Read it as the upper bound.

## While it runs, and after

    tools/launch.sh POOL status                 # nodes, orders, runs, holds, the last alarms
    tail -f POOL/marble/sched.log               # the scene, stage by stage
    tools/launch.sh POOL stop                   # stop: the job is cancelled, nothing is deleted

`POOL` is printed by `start.sh` (`<checkout>runs/NAME`). The film lands in `POOL/marble/film/` as `film_4k.mp4`
(here 960 x 540) and `film_1080.mp4`; `film/delivery.json` is written when the scene went out without something
it was asked to carry and says what; `sched.log` ends with `scene finished in N min`. A run that stops to wait
for a person writes `POOL/marble/blocked.json` and a line in `POOL/alarm.log`; `tools/launch.sh POOL resume
POOL/marble` lets it go on once what it names is put right.

Success: `POOL/marble/stop.flag` exists, `sched.log` ends with `scene finished`, both masters are in `film/`.
Failure: `POOL/marble/failed.flag` holds the reason. Waiting: `blocked.json`.
