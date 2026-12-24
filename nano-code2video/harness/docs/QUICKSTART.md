# Quick start: from nothing to a first film

Three steps of rising cost: a smoke test that needs no GPU and no model, a minimal film on one node of 4 GPUs,
and production settings that scale with the nodes you offer. Read [docs/LIMITATIONS.md](LIMITATIONS.md) before you
spend anything: this is a Research Preview, tested on one cluster.

`ROOT` below is a folder on the file system that the login node and all compute nodes share. Commands are run
on the login node; each of them is light (it writes small files, submits one job or starts one process).

## 1. What you need

| Requirement | Notes |
|---|---|
| A Slurm cluster | `sbatch`, `squeue`, `scancel`; GPU nodes (developed on H100, in shapes of 1, 2, 4 and 8 GPUs) and small CPU nodes; a file system shared by all of them |
| Linux with bubblewrap (`bwrap`) | every session, every Blender task and every farm worker runs in a sandbox; the one that ships inside the Codex CLI package will do |
| Blender 4.5 LTS | 4.5.17 was used. The nodes run every program with Blender's own Python 3.11; standard library only (the film stage uses the numpy that Blender ships) |
| `ffmpeg` | a static build, for sound and for the masters |
| Git and Python 3 (3.8 or newer) | on the login node for `tools/launch.sh` and the supply; on the nodes the shell programs use it to read the site file. Nothing is installed with `pip` |
| Codex CLI, logged in | author, judge and reviewer sessions; model and effort are named in the site file |
| Claude Code, logged in | judges and reviewers of the second family, optional authors |
| The asset library (its content is optional) | CC0 material, about 25 GB, used only by runs whose config says `assets`; `tools/library_fetch.py` fills it from Poly Haven and ambientCG. Its folder `ROOT/assets` must exist all the same; it may be empty (section 2) |
| 1 GB free in the home folder | below that the nodes take no session |

Each session gets a home folder of its own with a copy of the login whose refresh token is blanked, so no
session can rotate your login. A run without the smoke settings spends model quota on both accounts; the
harness never works around an account's spend cap ([ARCHITECTURE](ARCHITECTURE.md), "Holds").

## 2. Get the tree and describe your site

The launcher freezes the entire Git checkout for each pool. Give it a standalone copy of the harness.
If you already have that copy at `ROOT/exp/c2v`, enter it and continue with the site configuration below.

For a first install, start at the root of a full nanolize checkout containing `nano-code2video/harness/`.
Set `ROOT` to a new absolute path on the shared filesystem. These commands use Git’s `subtree` extension
to create a local branch and clone it into a separate directory.

```bash
mkdir -p "${ROOT:?Set ROOT to a shared directory}/exp" "$ROOT/assets"
git subtree split --prefix=nano-code2video/harness -b c2v-standalone
git clone --no-local --single-branch --branch c2v-standalone . "$ROOT/exp/c2v"
cd "$ROOT/exp/c2v"
```

The checkout lives at `ROOT/exp/NAME`: pools, test results and the frozen copies of the install are made beside
it under `ROOT/exp/`, and the sandbox looks for the asset library at `ROOT/assets`.

**Make the folder `ROOT/assets` even if you will never use the library.** `tools/launch.sh POOL check` looks
for it. On a new root without it the check prints `NOT OK` for the line "library of external material as the
sandbox will see it", exits 1, and `examples/minimal/start.sh` stops there. An empty folder is enough: with it
the same check says `ok` on every line and exits 0.

Everything that belongs to one cluster and one account is in one JSON file, the **site file**: the Slurm
account and partitions, what one node of each kind asks of Slurm and for how long, where Blender, `ffmpeg`,
bubblewrap and the two model CLIs are, the two logins, and the default models. No program has a built-in value
for any of it.

```bash
cp site/site.example.json site.json              # untracked; listed in .gitignore
$EDITOR site.json                                # replace every <PLACEHOLDER>; docs/SITE.md explains each key
python3 siteconf.py                              # checks the file and says which one is in force
```

The site file is found through the environment variable `C2V_SITE` (a path) or, without it, as `site.json` at
the root of the checkout. [docs/SITE.md](SITE.md) is its guide; `site/site.example.json` is the template, and
it is refused as long as a placeholder is left in it. `python3 siteconf.py` checks the shape of the file only;
whether the paths exist is checked later by `tools/launch.sh POOL check`.

The keys you will fill in:

| Keys | What |
|---|---|
| `slurm.account`, `slurm.cpu_partitions`, `slurm.job_logs` | what every job is charged to, where jobs without a GPU go, where test jobs write their logs |
| `slurm.kinds` | for each kind of node the supply can order: `request`, the `sbatch` options of one such node, and `minutes`, the longest time it may ask for |
| `blender.dir`, `blender.gpu_cache` | Blender 4.5 LTS, and a writable folder for the render workers' GPU cache |
| `tools.ffmpeg`, `tools.bwrap`, `tools.codex_package`, `tools.claude` | the programs the sandbox brings to a session |
| `logins.codex`, `logins.claude`, `home` | the two login files (sessions get copies without the refresh token), and the real home folder as an absolute path: the sandbox hides it from every session, and its free space is watched |
| `box.hide` | the folders that sessions must not see besides `/home` and the real home, which the sandbox hides by itself: list the shared file systems here. With an empty list a session can read on them whatever your account can read |
| `box.aliases` | optional; earlier names of the session's home, only for continuing scenes that an earlier install delivered. A new site needs none |
| `models.codex`, `models.claude` | the models of sessions when a run names none; the measured runs used `gpt-6.3-astra` and `claude-fable-5-2` |

Inside the sandbox a session's home is always `/home/c2v`; that name is a constant of the tree, not a setting.

What is in the library is optional: no run reads it unless its config says `"assets": true`, and that is off
by default. To fill the folder, in a batch job and not on the login node:

```bash
python3 tools/library_fetch.py $ROOT/assets --list LIST_FILE     # one item a line: ph:<id> (Poly Haven) or acg:<Id> (ambientCG)
```

The tree ships the fetcher, not a list of items: which items a library holds is your choice.

### Why a clean Git checkout

A pool never runs your working tree. `launch.sh POOL init` copies the commit you are on (`git archive HEAD`)
to a folder beside the checkout, `ROOT/exp/NAME.POOLNAME`, and writes `POOL/install.json` with the commit and a
digest of every program. Each run is pinned to those digests; a node whose code differs refuses the run. So:

- commit before `init` (it refuses uncommitted changes), and
- keep working on the checkout while a pool runs: the pool has its own copy.

`site.json` is untracked and ignored, so it does not make the checkout dirty. `init` copies the site file into
the pool's install and records its digest: a pool keeps the site settings it was made with. To change the code
or the site file under a pool, commit and make a new pool.

## 3. Prove the install without spending anything

Jobs for one CPU node each. No model, no login, no GPU.

```bash
cd $ROOT/exp/c2v
tools/job.sh tests/ck.sh $PWD ck "tree_imports tree_names tree_pin"      # a chosen set of tests, in the sandbox
tools/job.sh tools/drystart_job.sh $PWD 40                               # the real start path, with stand-in sessions
```

`tools/job.sh` is `sbatch` with the account and the CPU partitions of the site file; `--print` shows the line
without submitting. The logs go to the folder `slurm.job_logs` of the site file.

**Tests.** `tests/ck.sh TREE [NAME] ["TEST TEST ..."]` runs tests in the sandbox, one after another. The third
argument picks them by file name without `.py`; a name that is no test is a failure. The log has one line per
test and ends with the verdict, `RESULT PASS: ran N, passed N, failed 0, timed out 0`; the exit code is 0 only
for `RESULT PASS`. The results are kept in `ROOT/exp/v4ck/NAME-JOBID/`.

Without a list the job takes every test of `tests/core/` and `tests/more/`, and **one job cannot finish them**.
The script stops its loop after 3300 s (the job asks for 60 minutes), a single test may take up to 900 s, and
the suite is 477 tests and more than seven hours of test time (26,316 s in one measured run, when the tree
had three tests fewer).
A job that is cut says so in its last line: `RESULT FAIL: the run ended with rc 124 before its verdict (124: at
its limit of 3300 s), after N tests; the tests behind them did not run`. To run the whole suite, start several
jobs side by side and give each its share of the names. The runs that checked the release candidate used about 16 nodes
of 64 CPUs for 20 minutes, with several loops side by side on each node; the tree ships no launcher for that.

Two tests, `pool_hold` and `pool_records`, expect a node on which no GPU is visible: they pass on a CPU node
and fail on a node of a GPU partition.

**Dry start.** `tools/drystart_job.sh TREE [MINUTES] [CONFIG]` runs the real start path with stand-in sessions
on one CPU node; its log ends with `DRY START PASS` or with what failed.

**The smoke example** goes one step further than the dry start: one scene from its lead to its film on one CPU
node, with stand-in sessions that write a small fixed scene of boxes, Cycles on the CPU, the real scheduler,
sandbox, votes, farm workers and encode.

```bash
examples/smoke/start.sh                          # from a clean checkout; submits one job, prints the log to watch
```

Expect 10 to 12 minutes of one 24-core node once the job has started <!-- VERIFY: to be measured on the final tree -->. The
log's last line is `SMOKE PASS: ...` or `SMOKE FAIL: ...`, and the result is a 2-second film of boxes,
`film_1080.mp4` and `film_4k.mp4`, in the result folder that the command prints (under `ROOT/exp/smoke`). The
smoke test says that the install works; it says nothing about what a model would make.
[examples/README.md](../examples/README.md) describes all three examples, and
[examples/smoke/README.md](../examples/smoke/README.md) says what in the smoke test is real and what is not.

## 4. The minimal example: a complete film on one node of 4 GPUs

The minimal example is one film of one 4-second shot with real sessions, sized so that a single node of 4 GPUs
carries the sessions and the frames. Two commands come before anything is spent:

```bash
examples/minimal/dry.sh                          # optional: the same config with stand-in sessions on 1 GPU (about 0.2 GPU hours, no model)
examples/minimal/start.sh first                  # freezes the install, checks, makes the run; orders nothing
```

`start.sh first` makes the pool `ROOT/exp/c2vruns/first` and in it the run `marble` from
`examples/minimal/minimal.json` (a glass marble rolls across a desk: one take of 96 frames at 960 x 540), prints what the run is expected to use, and prints the one command that is
left. **That command spends**: it starts the supply with the options of `examples/minimal/supply.opts` (one
job of 4 GPUs at most, no other job), and model sessions start within minutes. `examples/minimal/start.sh NAME
--go` does all of it in one step.

What the launcher does is these four commands, and a scene of your own is the same four with your config:

```bash
I=$ROOT/exp/c2v; P=$ROOT/exp/c2vruns/mine        # the install; a new pool
$I/tools/launch.sh $P init                       # freeze the committed install for this pool
$I/tools/launch.sh $P check                      # logins, home space, library, Blender, CLIs; starts nothing
$I/tools/launch.sh $P scene marble $I/examples/minimal/minimal.json --hi 30 --med 80
$I/tools/launch.sh $P supply $(cat $I/examples/minimal/supply.opts)     # orders nodes: from here on it spends
```

`check` must say `ok` on every line; it wants the Codex login to be valid for 8 more hours and the Claude login
for one more hour. If its one `NOT OK` is the line about the library, the folder `ROOT/assets` is missing:
`mkdir -p $ROOT/assets` (section 2), then `check` again. `scene` validates the config (a key that no program
reads is refused), pins the run and registers it; it starts nothing. `--hi` and `--med` are the numbers of session homes the run may ever use.
`supply` starts one background process that orders nodes. [examples/minimal/README.md](../examples/minimal/README.md)
explains the config key by key and the supply line option by option. A config holds only what differs from the
defaults; the brief is a plain text file named by `"scene"`:

```json
{"scene": "/path/to/brief.md", "res": [960, 540], "max_shots": 1, "min_shots": 1, "frames_total": 240}
```

That is a valid config, not a recommended one: the measured one-shot runs set about 75 keys (session clocks,
the checks that act, sound, proof), and the examples carry complete configs.

`scenes/` and `films/` hold example briefs; `@INSTALL@/scenes/corner.md` names a brief that ships with
the install. A film of several scenes uses `film` in place of `scene` ([docs/FILM.md](FILM.md)). All keys:
[docs/CONFIG.md](CONFIG.md).

## 5. Production settings

The production example scales with what the supply may order. How much runs at once is set by the options of
`supply`, not by the config, and these four are hard limits:

| Supply option | Limits |
|---|---|
| `--max-sess` | Slurm jobs for sessions, alive or on order |
| `--max-farm` | Slurm jobs for frames, alive or on order |
| `--farm-gpus` | GPUs for frames, over all such jobs |
| `--max-gpus` | GPUs of the pool in all (0: no such limit) |

```bash
$I/tools/launch.sh $P scene corner $I/examples/production/production.json
$I/tools/launch.sh $P supply $(cat $I/examples/production/supply.opts)        # at most 80 GPUs
```

`examples/production/production.json` names a brief and nothing else: it is the tree's defaults, a team scene
of three shots at 3840 x 2160. What changes with the cluster is the supply line, not the config:
`supply.16.opts`, `supply.40.opts` and `supply.200.opts` beside it are the same supply for a cluster that
offers 16, 40 or 200 GPUs. [examples/production/README.md](../examples/production/README.md) says what each
supply option costs when it is raised, and what more nodes do and do not buy. This config was not run for this
release; its expected use is an estimate of `trials/estimate.py` (section 6).

**Recommended settings** are the defaults of the tree. `"profile": "film"` turns on, with one word, the checks
that act on what they find, and lists at launch the ones left off so that each is accepted by name
([docs/PROFILES.md](PROFILES.md)). Two options have evidence from inside real runs and are worth turning on:
`"hard_versions": 3` and `"lock_queue": true` ([RESULTS](RESULTS.md), "Mechanisms"). Both are off by default.

**Experimental options** are everything else in the table of [LIMITATIONS](LIMITATIONS.md), "Experimental
options". They are off by default; several have no evidence of a gain, and two are not recommended as they are.

## 6. What it costs

| Step | Wall time | GPUs | Model use | Measured? |
|---|---|---|---|---|
| a chosen set of tests | one job, stopped after 3300 s at the latest | none (one CPU node) | none | <!-- VERIFY: to be measured on the final tree --> The whole suite: about 16 nodes of 64 CPUs for 20 minutes when the release candidate was checked |
| dry start | up to the minutes you give it (the job asks for 100 at most) | none (one CPU node) | none | <!-- VERIFY: to be measured on the final tree --> |
| smoke example | 10 to 12 min | none (one CPU node of 24 cores) | none | by the example's author; <!-- VERIFY: to be measured on the final tree --> |
| minimal example, dry | about 0.2 GPU h by the example's own figure | 1 GPU | none | by the example's author; <!-- VERIFY: to be measured on the final tree --> |
| minimal example | 80 to 105 min | one node of 4 GPUs, 6 to 8 GPU h | 120 to 160 M input tokens of the author model; a few dollars of Claude seats | no: expected by the example's author from the measured runs <!-- VERIFY: the minimal example with real sessions --> |
| one shot of 10 s, 240 frames, 960 x 540, team mode | 96 to 171 min | 0.4 to 1.0 render GPU h; 7.0 allocated GPU h for the one run that had a pool to itself (limit 20 GPUs) | 150 to 213 M Codex input tokens (about 98 % cached), 0.4 to 0.6 M output; $4 to $17 Claude | yes: 15 delivered runs ([RESULTS](RESULTS.md)) |
| production example: three shots of 120 frames, 3840 x 2160 | 2.2 to 2.8 h | 11 GPU h for frames at the baseline's mean (2 to 32 between its fastest and slowest shot), plus the nodes' idle time | 0.75 billion input tokens of the author model; $13 Claude | no: an estimate of `trials/estimate.py`, given in [examples/production/README.md](../examples/production/README.md); not run |
| three shots, 120 frames, 3840 x 2160, with research (`trials/short_b.json`) | 2.4 to 3.0 h | 20 to 63 GPU h | 0.75 billion Codex input tokens; $46 Claude | no: an estimate ([docs/TRIAL.md](TRIAL.md)); this scene has not been run |
| the showcase films, 40 s to 3.5 min at 3840 x 2160 | 3.5 to 32 h | 26 to 91 render GPU h; 90 to 372 allocated where recorded | hundreds to ten thousand sessions | yes, with earlier installs and with work by hand ([RESULTS](RESULTS.md), "Showcase films") |

At the list prices that [docs/TRIAL.md](TRIAL.md) uses for its estimate ($8 a million input tokens, $0.40
cached, $40 output), the Codex side of a one-shot run comes to about $100 to $135. Your prices and cache rates
will differ.

`python3 trials/estimate.py CONFIG.json` scales a measured baseline to a config before you start.

### How to cap cost

- **Nodes.** The four supply options above are hard, whatever the runs ask for. Start small:
  `--max-sess 1 --farm-gpus 4 --max-farm 1 --max-gpus 8`.
- **The scene.** `res`, `frames_total`, `max_shots`, `shot_cands` (candidates per shot), `max_packages`, `dp`
  (camera proposals), `research` and `budget` (render seconds per frame the lock aims at) set how much work a
  scene is. `mode: "solo"` lets one session make the scene alone.
- **Sessions.** Options after the config go to `pool/mkrun.py`: `--hi N --med N` set how many session homes the run
  may ever use, which bounds its sessions. A run that has none left waits for a person; it takes no more.
- **Clocks.** There is no budget in tokens or dollars inside the harness. A session uses its clock to the end as
  a rule, so the number of sessions times their minutes (`shot_min`, `build_min`, ..., `time_scale`) is what to
  watch. The table "What bounds the cost" in [examples/README.md](../examples/README.md) lists every bound.
- **The account.** Set a spend cap on the model accounts themselves. When an account refuses work, the pool
  holds that kind of session, tells you, and goes on when the account answers again.
- **By hand.** `pause` stops new sessions of one kind; `stop` cancels the pool's jobs. Neither deletes anything.

## 7. Watch a run, hold it, stop it

```bash
$I/tools/launch.sh $P status                     # nodes, orders, runs, holds, the last alarms (reads files only)
tail -f $P/supply.out                            # every order and why
tail -f $P/marble/sched.log                      # the scene, stage by stage
cat $P/alarm.log                                 # what needs a person
python3 $P/install/records.py $P/marble summary  # the event log, summarised

$I/tools/launch.sh $P pause codex "why"          # no new Codex session starts (also: claude)
$I/tools/launch.sh $P go codex                   # lift it
$I/tools/launch.sh $P resume $P/marble           # a run that stopped to wait for a person goes on
$I/tools/launch.sh $P stop                       # no new node, jobs cancelled, running tasks back to the queue
```

A run that stops to wait has `RUN/blocked.json` with the reason and the ways to go on, and one line in
`POOL/alarm.log`; it has not failed. Tools that act on a run come from the pool's own install, because the run
is pinned to it: `$P/install/restart.sh RUN` starts the scheduler again, `python3 $P/install/redo.py RUN --from
4-shots` takes a scene back to a stage, `python3 $P/install/gate.py RUN` shows what a waiting run waits for.

To go on after `stop`: move `$P/stop.flag` aside and start the supply again; the runs continue where they
were. Nothing is deleted by any of these commands.

## 8. Where the film lands

| File | What |
|---|---|
| `POOL/RUN/film/film_4k.mp4`, `film_1080.mp4` | the masters; `film_4k.mp4` has the size of `res` |
| `POOL/RUN/film/delivery.json` | what was delivered and what it lacks (open findings, a missing proof, a level that was lowered) |
| `POOL/RUN/sched.log`, `events.jsonl` | the run in words; every event as one line |
| `POOL/RUN/report.json` | `python3 $P/install/report.py RUN`: tasks and minutes per stage |
| `POOL/pool_report.json` | `python3 $P/install/poolreport.py POOL`: nodes, GPU hours and model use of the pool |

Read `delivery.json` before you judge a film: a delivered film can lack things, and the record says which.
Model use per session comes from `python3 $P/install/usage.py RUN --out FILE.json`; it opens the sessions' own
logs, so run it in a job on a compute node.

## Next

- How the parts fit: [docs/ARCHITECTURE.md](ARCHITECTURE.md)
- Every setting: [docs/CONFIG.md](CONFIG.md)
- What was measured: [docs/RESULTS.md](RESULTS.md); what does not work: [docs/LIMITATIONS.md](LIMITATIONS.md)
