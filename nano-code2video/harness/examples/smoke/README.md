# Smoke: the whole pipeline without a GPU and without a model

One scene goes from its lead to its film on one CPU node. Every session is a stand-in (`kit/fake.py`), so no
model is called, no login is read and no token is spent; everything around the sessions is the real thing.

    examples/smoke/start.sh            # from a clean git checkout; prints the job id and the log to watch

It submits one job (`examples/smoke/job.sh`, 24 cores, 48 GB, 70 minutes at most) to the CPU partitions of the
site file. Nothing else is ordered: the supply of the pool talks to its stand-in cluster.

| File | What |
|---|---|
| `start.sh` | the launcher: reads the site values, submits `job.sh` |
| `job.sh` | the job: a pool, one scene, one node, the checks; also used by `examples/minimal/dry.sh` on a GPU |
| `smoke.json` | the scene's config: two shots of 18 and 24 frames at 480 x 270, short clocks, a look pass, Claude seats on |
| `cpu-render.patch` | six lines of `kit/cuda_setup.py`: Cycles on the CPU where no CUDA device is found |

## What is real and what is not

Real: `tools/launch.sh init` (the frozen copy of the commit and its digest), `launch.sh scene` (the check of the
config keys, the release pin), the supply and its decisions, a node started the way Slurm starts one (a copy of
`node/head.sh`), the node agent, the scheduler it hosts, the queue, the sandbox around every session and every Blender
task, the kit's build, preview and lock programs, the blind votes, the look pass, the farm workers, the quality
check (started, never waited for), `ffmpeg`, the two masters and their read-back.

Not real:

- The sessions. The stand-in writes one small fixed scene (three piles of boxes) whatever the brief says, and
  its judges answer without looking. The smoke says nothing about what a model would make.
- The GPU. A production tree renders on CUDA only and stops where there is none. On a node without a GPU the job
  therefore works on a throwaway clone of your checkout with `cpu-render.patch` committed on top, and the node
  agent pretends four GPUs (`SMOKE_GPUS`). Your checkout is not changed, and the patch is never part of a pool
  that renders a film: `tools/drystart_job.sh` and `tests/ck.sh` make the same change to a copy of the kit.
- The cluster. The supply's orders go to its stand-in (`SUPPLY_DRY=1`); the one node is started by the job.
- A stand-in Claude judge leaves no receipt of the pictures it was sent: each is asked a second time and then
  left out, so the votes of the smoke are decided by the first family alone.

## What to expect

The log (`OUT/smoke-JOBID.out`; `OUT` is `ROOT/exp/smoke` for a checkout at `ROOT/exp/c2v`) shows the stages as
they end, then one line per check, then the verdict:

    05:15:27 +45 s: after 1-lead
    05:15:47 +65 s: after 2-build
    05:16:27 +105 s: after 3-look
    05:20:13 +331 s: after 4-shots
    05:22:08 +446 s: after 5-fix
    05:23:44 +542 s: after farm open, 0 frames
    ...
    05:25:31 +649 s: the wait ended
    ok   the scene ran to its end -- finished
    ok   the scheduler says "scene finished" -- 10.5 min by its own clock
    ok   every stage left its record: 1-lead, 2-build, 3-look, 4-shots, 5-fix, 6-farm, 7-film -- on disk: ...
    ok   the farm rendered every frame of every shot -- 42 of 42 frames, 2 shots
    note the farm workers rendered on: 'CPU (fallback, smoke example)'
    ok   film/film_4k.mp4 is encoded and was read back -- 170754 bytes, frames 42, size [480, 270], sound True
    ok   film/film_1080.mp4 is encoded and was read back -- 791306 bytes, frames 42, size [1920, 1080], sound True
    ...
    SMOKE PASS: a scene of stand-in sessions went from its lead to film_4k.mp4 and film_1080.mp4 in 649 s (Cycles on the CPU)

**Success** is the last line `SMOKE PASS: ...` and exit code 0 of the job. **Failure** is `SMOKE FAIL: ...`, with
the failed checks marked `FAIL` above it and the last lines of the scheduler, the node, the farm workers and the
alarm file printed after them. A log that ends without either line means the job was cut (its time limit, a node
that went): that is a failure too.

What is left behind, in `OUT/smoke-JOBID/`:

| Path | What |
|---|---|
| `pool/smoke/film/film_1080.mp4`, `film_4k.mp4` | the film: 42 frames, 1.75 s, with its sound |
| `pool/smoke/film/delivery.json` | only when the scene went out without something it was asked to carry: what it lacks |
| `pool/smoke/sched.log` | the scene, stage by stage |
| `pool/smoke/stage/*.json` | the record of every stage |
| `pool/smoke/farm/out/` | the rendered frames |
| `pool/log/node-smoke-1.log`, `pool/supply.out`, `pool/alarm.log` | the node, the supply, the alarms |
| `report.json` | the checks of the job in one file |
| `pool/smoke/s/` | the folder of every session and every code task: its prompt, what it wrote, its log |
| `install/` | the frozen copy the pool ran from (the patched clone it was made from is removed at the end) |

Nothing removes the result folder, and it is not small: 11,000 files and 2.1 GB when measured (the job prints
both in its line `result folder ...`), 1.9 GB of them the render caches Blender leaves in `pool/smoke/s/*/cache`.
Delete `OUT/smoke-JOBID/` once the verdict is read; nothing else refers to it. On a file system with a quota on
the number of files, point `OUT` somewhere with room.

## How long

Measured with `smoke.json` as it is, on nodes of 24 cores (216 stand-in sessions, 22 code tasks, 42 frames at
480 x 270):

| Node | From the start of the job to the film | Minutes per stage |
|---|---|---|
| a CPU node: Cycles on the CPU throughout (one run) | 649 s | `1-lead` 0.4, `2-build` 0.3, `3-look` 0.7, `4-shots` 3.8, `5-fix` 1.9, `5b-look` 1.6, `6-farm` 1.7, `7-film` under 0.1 |
| a GPU node with its card hidden from the job (three runs) | 551 s, 551 s, 554 s | `1-lead` 0.3 to 0.4, `2-build` 0.3 to 0.4, `3-look` 0.5 to 0.6, `4-shots` 3.3 to 3.4, `5-fix` 1.6, `5b-look` 1.4 to 1.5, `6-farm` 0.9 to 1.1, `7-film` under 0.1 |

So: about 11 minutes on a CPU node, plus the wait in the queue before and about a minute and a half after the
verdict until the job has stopped its pool and ended. The second row is not a CPU-only time: there one of the four
farm workers still rendered on the card (see the last section). Most of the time is Blender on the CPU: the set
builds and the locks of stage `4-shots`, the fix, the look pass, then the farm. The scene may take 45 minutes
before the job gives up (`MINUTES`), the job itself 70. The job prints its own `note minutes per stage` line.

## Other uses of the job

    sbatch -A ACCOUNT -p PARTITIONS -o OUT/NAME-%j.out examples/smoke/job.sh TREE OUT [CONFIG] [MINUTES] [NAME]

- another config: any scene config works whose keys the stand-in sessions can serve, for example the
  `trials/dry*.json` of the tree without their `"kit": "@KIT@"` line;
- on a GPU node (`--gres=gpu:1`): the tree is used as it is, without the patch, and the farm renders on the GPU.
  `examples/minimal/dry.sh` does this with the config of the minimal example.
- on a GPU node with the GPU hidden from the job (`CUDA_VISIBLE_DEVICES=-1`): the job takes the CPU path, but
  the node agent gives every farm worker a GPU number of its own, so the first worker still finds the card. The
  line `note the farm workers rendered on` says what each worker used.
