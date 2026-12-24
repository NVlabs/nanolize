# Architecture

This page explains how the parts of **nano code2video harness** work together. Each part links to its own guide. [docs/MAP.md](MAP.md) lists every program in one line.

Three ideas carry the design.

1. **The scheduler is a program, not an agent.** It owns the task graph of one run, hands files from one stage
   to the next, keeps the clocks and counts the votes. It decides nothing about the picture.
2. **The run folder is the whole state.** Everything a run knows is files in one folder on the shared file
   system: the journal of tasks, the queue, the hand-overs, the ballots, the frames. Any process may die and be
   started again on any node.
3. **Sessions are isolated and short.** A model session sees one work folder inside a sandbox, does one task
   against a clock and hands in files. Sessions never talk to each other. Where several versions compete, fresh
   sessions that see only the pictures choose between them.

## The parts

```mermaid
flowchart TB
  subgraph login["Login node: light processes only"]
    L["tools/launch.sh POOL ..."]
    M["pool/mkrun.py: validate the config,<br/>pin the run to the install, register it"]
    S["pool/supply.py: one process;<br/>orders and releases Slurm jobs from demand"]
    L --> M
    L --> S
  end

  subgraph pool["Pool folder on the shared file system"]
    I["install: frozen copy of one commit<br/>(install.json: commit and digests)"]
    R["RUN/: config.json, tasks/ (journal), lease/,<br/>q/ (task queue), hand/, stage/, reports/,<br/>farm/ (frame queue), film/, events.jsonl"]
    N["nodes/ (heartbeats), holds/, alarm.log,<br/>supply.out, runs.txt"]
  end

  subgraph node["Compute node: one Slurm job = one node agent"]
    A["node/head.sh -> node/agent.py"]
    D["sched.py (a scene) or drivers/film.py (a film):<br/>hosted by whichever node finds the run without one"]
    B["node/box.sh: the sandbox around every session<br/>and every Blender task"]
    X["sessions: Codex CLI or Claude Code<br/>(authors, reviewers, judges)"]
    C["code tasks: build, preview, lock, proof"]
    W["node/pworker.py: farm workers,<br/>one per free GPU"]
    A --> D
    A --> B
    B --> X
    B --> C
    A --> W
  end

  M --> R
  S -- "sbatch node/head.sh" --> A
  D -- "writes tasks" --> R
  A -- "claims tasks, returns results" --> R
  W -- "claims chunks, publishes frames" --> R
  A -- "heartbeat" --> N
  S -- "reads demand" --> N
  S -- "reads queues and forecasts" --> R
```

### Pool and install

A **pool** is a folder that holds runs, the nodes that work on them and one supply. `tools/launch.sh POOL init`
freezes the committed install into a copy for the pool (`git archive HEAD`) and writes `POOL/install.json` with
the commit and a digest of every program. A run is pinned to those digests ([pool/release.py](../pool/release.py)); a node
whose code differs refuses the run and leaves with exit code 78. This is why the install must be a clean Git
checkout, and why work on the tree can go on while a pool runs.

What belongs to one cluster and one account (the Slurm account and partitions, what a node of each kind asks
of Slurm, where Blender, `ffmpeg`, bubblewrap and the model CLIs are, the logins, the default models) is not in
the programs but in the **site file**, read by `siteconf.py` ([docs/SITE.md](SITE.md)). `init` copies the site
file into the pool's install and records its digest, so a pool keeps the site settings it was made with.

### Supply

[pool/supply.py](../pool/supply.py) is one light process on the login node. Every 30 seconds it reads files only (node
heartbeats, the runs' queues, farm forecasts) and decides which Slurm jobs to ask for: nodes for sessions (few
GPUs, several sessions per GPU), nodes for frames (any shape the cluster has free, may be preempted), and nodes
without a GPU for judges, reviewers, sound and schedulers. Its limits (`--max-sess`, `--max-farm`, `--farm-gpus`,
`--max-gpus`) are hard. Nodes that are no longer needed leave by themselves. The options are in
[docs/CONFIG.md](CONFIG.md); when frames-only nodes are ordered ahead of a farm is in [docs/FARM.md](FARM.md).

### Node agent

Every Slurm job runs the same program, [node/agent.py](../node/agent.py), started by [node/head.sh](../node/head.sh). It pulls work
from all runs of the pool: it claims a task by an atomic rename in `RUN/q/`, starts it in the sandbox, supervises
it against its clock and writes the result record. Several sessions share one GPU; a task that times renders gets
a GPU to itself. GPUs without sessions run farm workers once a farm is open. When a node is told to stop, its
tasks go back to the queue; tasks held by a node whose heartbeat has stopped are taken back by any other node.

### Scheduler

[sched.py](../sched.py) runs one scene; [drivers/film.py](../drivers/film.py) runs a film of several scenes and starts one
`sched.py` per scene. Both are built on [common/lib.py](../common/lib.py): every task is written to the journal
(`RUN/tasks/NAME.json`) before it is handed out, and exactly one scheduler holds the lease (`RUN/lease/`) and
writes a heartbeat. A node that finds the heartbeat stale starts the next term; a restarted scheduler walks
through the same stage code and does not hand out a journalled task twice.

A **gate** is a check after which the scheduler declines to go on (too few successful authors for a shot,
evidence that no longer matches its receipt, a contest with no valid ballot). The scene has not failed: it
writes `RUN/blocked.json` with the reason and the ways to go on, raises one line in `POOL/alarm.log`, and waits
for `launch.sh POOL resume RUN`. The exit codes and the list of gates are in [SCENE.md](../SCENE.md), section
"Gates, holds and protected values".

### The box

Every session and every Blender task runs inside [node/box.sh](../node/box.sh), a bubblewrap sandbox. The real home is
hidden wherever it is (all of `/home`, and a home that lies elsewhere gets an empty folder in its place). The
shared file systems are hidden when the site file lists them under `box.hide`; with an empty list a session
can read on them whatever the account can read. Visible are the task's work folder (read-write), a home folder made for this
one session, Blender, the two model CLIs, `ffmpeg`, the kit (`~/kit`: helpers, craft cards, facts about the
machine; read-only) and, when the run's config says `assets`, the asset library (read-only). Inside the box
the session's home is always `/home/c2v`; the optional site key `box.aliases` shows it under earlier names as
well, for continuing scenes that an install with another name for that home delivered. The GPU and the
network to the model API pass through. Each session home holds a copy of the login whose refresh token is
blanked, so a session can never rotate the real login ([pool/mkrun.py](../pool/mkrun.py)). Only a task marked `web` (a
research session) may search and read the open web.

### Holds

When a model account refuses work (a spend cap, a login that ended, sessions that end without a step of work),
[node/hold.py](../node/hold.py) opens a **hold** on that kind of session for the whole pool: none starts, none is written
off, the clocks of waiting tasks stand still, and the supply orders nothing for them. A probe asks the account
again and lifts the hold when it answers. A hold is never worked around with another account or key.

## Stages of a scene

```mermaid
flowchart LR
  ref["0-ref<br/>research<br/>(optional)"] --> lead["1-lead<br/>story, shot contracts,<br/>blockout, packages"]
  lead --> build["2-build<br/>one builder per package;<br/>lighting, cameras,<br/>sound, simulation"]
  build --> look["3-look<br/>integrator;<br/>vote: lighting"]
  look --> shots["4-shots<br/>round 2 per package;<br/>candidates per shot;<br/>lock; vote: shot"]
  shots --> owner["4-owner<br/>package repair<br/>(optional)"]
  owner --> fix["5-fix<br/>fix per chosen shot;<br/>lock; vote: keep the fix?"]
  fix --> farm["6-farm<br/>every frame<br/>on the farm"]
  farm --> qc["6b-qc<br/>quality check<br/>of the frames"]
  qc --> film["7-film<br/>sound joined;<br/>masters encoded<br/>and read back"]
```

A stage ends when all its tasks are in or when its clock runs out. What each session is told about the stages
is the table in [SCENE.md](../SCENE.md), section "The team and the clock"; the stage names are those of
`RUN/stage/*.json` and of the event log. With `mode: solo` one session makes the scene alone and the lock, farm
and encode stay the same.

A **film** adds four stages around the scenes ([drivers/film.py](../drivers/film.py), [docs/FILM.md](FILM.md)): research for
the whole film (`0-ref`), a showrunner who writes what must agree across scenes and one text per scene
(`1-show`), the scenes side by side, each with its own scheduler (`2-scenes`), an editor (`3-edit`), and the cut
with judges who say whether the frames on both sides of each cut belong to the same film (`3-cut`). A delivered
film can be revised from viewing notes ([docs/FILM.md](FILM.md), "revising a delivered film").

### Lanes

A **lane** is work that runs beside the main stages and joins them at a fixed point: the simulation that
computes motion from data, the sound that follows the finished picture, baked media (gas, smoke, liquid), the
plan of a human figure. Their runner and modules are in `lanework/`. The optional film lanes (graphics on the
picture, 2D design sequences, archive material, people driven by motion capture) are described in
[docs/LANES.md](LANES.md). Every lane is off unless its config key is set.

## Judges and blind votes

Wherever versions compete (lighting, cameras, hard packages, shot candidates, a fix against the version before
it, finishes) the scheduler renders the same views of each version and asks fresh sessions, the **judges**, to
choose. A judge sees the pictures and a question with a fixed answer schema, never the code and never who made
which side. Seats come from two model families (Codex CLI and Claude Code) unless the config turns one off.
[common/ask.py](../common/ask.py) holds the rules:

- **Receipts.** A Claude judge gets its pictures inside its one message and has no tool; the node keeps a
  receipt of what was sent, and a ballot counts only if the receipt names exactly the pictures of its question.
- **The same picture twice.** A pair whose pictures do not differ is not sent to anybody; the seat is recorded
  as a tie, marked `identical`.
- **Control pairs.** A share of seats (`control_share`) gets a twin whose two sides are one and the same
  picture. The twin's answer goes to `RUN/reports/controls.jsonl` and to no decision; it measures how often a
  judge names a side when there is none.

Besides votes there are **close looks** (seats that answer yes or no about one named detail, at 1:1), reviewers
and checklists (they write notes for the next author), and report-only checks whose findings can be followed to
a fix or closed (`closure`, [SCENE.md](../SCENE.md)). How versions of a hard package are compared is in
[SCENE.md](../SCENE.md), "Versions of hard packages"; the round in which a finding goes back to the author of
the package that caused it is in [docs/OWNER.md](OWNER.md).

## Locks

A **lock** is the step that turns an author's code into the file the farm will render. It is a code task with
a GPU to itself ([kit/shotcheck.py](../kit/shotcheck.py)): it builds the shot, forces the contract's values
(frame range, rate, resolution), decides the motion blur, times a frame, sets the sample and time limits, saves
the file again, renders the proof pictures that reviewers and judges will see, and checks the rules of the
contract (`not_black`, `resolution_ok`, `time_ok`, `must_see_ok` and others). Its report and digests are the
evidence behind every later decision about that version ([common/evidence.py](../common/evidence.py)): a
version whose evidence is gone or no longer matches is a gate, not a guess. A long take is also looked at over
its whole length, on a reel.

With `lock_queue` the independent pictures of a lock are shared with idle farm workers and the chosen shots are
rendered while the fixes run ([docs/FLOW.md](FLOW.md)). `drivers/take.py --locks --only` repeats one lock that ran out
of time ([docs/RELOCK.md](RELOCK.md)).

## Farm

When the shots are chosen and locked, the scheduler cuts their frames into chunks in `RUN/farm/todo/` and opens
the farm. Workers ([node/pworker.py](../node/pworker.py), one per free GPU on any node of the pool) claim a chunk by an
atomic rename, load the locked file, render with Cycles and publish frame by frame; a chunk that comes back
costs only the frames that were not finished ([common/fq.py](../common/fq.py)). The price of a frame is re-estimated from the
frames that have come back, and the supply follows the remaining need ([common/farmprice.py](../common/farmprice.py),
[docs/FARM.md](FARM.md)). Each frame is published with a small record of its own, written last: a frame without
it does not count as done.

After the farm, `6b-qc` reads the frames (flicker, steps, soft frames) and `7-film` joins the sound and encodes
`film_4k.mp4` and `film_1080.mp4`. Every encoded file is read back and must be what was meant: its pictures,
its sound, its colour tags. `RUN/film/delivery.json` says what was delivered and what it lacks.

## Proof

For a scene whose motion comes from data (a program integrates something and the picture is keyed from its
numbers), a **proof** run answers three questions with evidence: is the program a simulation, does the picture
move as the data says, and can a viewer see it. It is one CPU job without a model ([drivers/proofrun.py](../drivers/proofrun.py),
[docs/PROOF.md](PROOF.md)). Other views of a finished scene (a mesh view, one setting changed) are in
[docs/VARIANT.md](VARIANT.md).

## Records

| Record | Where | What |
|---|---|---|
| journal | `RUN/tasks/` | every task that was handed out, with its deadline |
| event log | `events.jsonl` in the film's run (a scene without a film keeps its own) | one appended line per event: task out, start, hand-in, retry, stage start and end, farm chunks, holds, blocks, anything done by hand |
| scheduler log | `RUN/sched.log` | the scene stage by stage, in words |
| stage records | `RUN/stage/*.json` | what each stage decided and why |
| ballots | `RUN/reports/` | every vote, the seats behind it, identical pairs, controls |
| delivery | `RUN/film/delivery.json` | what was delivered and what it lacks |
| reports | `RUN/report.json`, `POOL/pool_report.json` | tasks and time per stage; nodes, GPU hours and model use of a pool |
| usage | `python3 usage.py RUN` | model tokens and cost by session and attempt, kept work and void work apart |
| alarms | `POOL/alarm.log`, `POOL/supply.out` | what needs a person; every order and why |

`redo.py`, `restart.sh`, `node/hold.py open|close` and `pool/supply.py cancel` write a `hand` event themselves; for
anything else done by hand, `python3 records.py RUN note "what and why"` keeps the record honest
([SCENE.md](../SCENE.md), "The film's record"). [report.py](../report.py), [poolreport.py](../poolreport.py),
[usage.py](../usage.py) and [records.py](../records.py) read these files; reading the usage of a run opens
gigabytes of session logs and belongs in a job on a compute node.

## Where to read on

| Question | Page |
|---|---|
| Which program does what, and who imports it | [docs/MAP.md](MAP.md) |
| Every setting, environment variable and supply option | [docs/CONFIG.md](CONFIG.md) |
| What belongs to your cluster | [docs/SITE.md](SITE.md) |
| How to start, and what it costs | [docs/QUICKSTART.md](QUICKSTART.md), [examples/README.md](../examples/README.md) |
| What a session is told | [SCENE.md](../SCENE.md), `roles/`, `judge/`, `kit/` |
| What does not work yet | [docs/LIMITATIONS.md](LIMITATIONS.md) |
