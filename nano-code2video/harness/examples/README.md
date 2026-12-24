# Examples

Three ways in, from "does this install work at all" to "a film on as many nodes as the cluster gives".

| Example | What runs | Needs | Spends | Gives |
|---|---|---|---|---|
| [`smoke/`](smoke/README.md) | every stage of one scene, with stand-in sessions | one CPU node, Blender, ffmpeg, bubblewrap | no GPU, no model, no login; about 11 minutes of one 24-core node | a 2-second film of boxes: `film_4k.mp4`, `film_1080.mp4`; `SMOKE PASS` |
| [`minimal/`](minimal/README.md) | a complete film of one 4-second shot, with real sessions | one node of 4 GPUs, both model CLIs logged in | about 120 to 160 million input tokens of the author model, a few dollars of Claude seats, 5 to 8 GPU hours, 80 to 105 minutes | the film of the brief `minimal/brief.md` |
| [`production/`](production/README.md) | the tree's defaults, with the supply options for more nodes | what the cluster offers | grows with the brief and the config, not with the nodes | a scene at 3840 x 2160, or a film of several scenes |

Run them in this order. `smoke` proves the install; `minimal/dry.sh` proves the config of `minimal` on a GPU
without a model; `minimal/start.sh` is the first thing that costs money.

## What must be there

| What | Why | Where it is set |
|---|---|---|
| Slurm (`sbatch`, `squeue`, `scancel`) and nodes with NVIDIA GPUs | every node of a pool is a Slurm job; frames are rendered with Cycles on CUDA. The tree is written for 80 GB cards | account, partitions and the shapes of the node jobs: the site file |
| a file system the login node and the compute nodes share | the checkout, the pools, the asset library | the place of the checkout |
| Git | a pool is made from a commit | – |
| Python 3 on the login node | the tools use the standard library only; nothing is installed with `pip` | – |
| Blender 4.5 LTS (the runs behind this release used 4.5.17) | builds and renders every scene; its own Python (3.11, with numpy) is the Python of the compute nodes | site file: `blender.dir`, `blender.gpu_cache` |
| a static `ffmpeg` (used here: 9.0.2) | previews, reels, the masters and their read-back | site file: `tools.ffmpeg` |
| bubblewrap (`bwrap`) | the sandbox around every session, every Blender task and every farm worker. The runs here used the one the Codex CLI package brings | site file: `tools.bwrap` |
| Codex CLI, logged in | the author sessions and the first family of judges | site file: `tools.codex_package`, `logins.codex`, `models.codex` |
| Claude Code, logged in | the second family of judges, reviewers, the second version of the hero package | site file: `tools.claude`, `logins.claude`, `models.claude` |
| the folder of the asset library; the library in it is optional | `tools/launch.sh POOL check` says `NOT OK` and exits 1 when the folder is not there, also for a config that uses no library. An empty folder is enough: `mkdir -p ROOT/assets`. What is in it is CC0 material the sessions may use when the config says `"assets": true` | the folder `assets` two levels above the install (`ROOT/assets` for a checkout at `ROOT/exp/c2v`) |

The site file is one JSON file per cluster and account: [docs/SITE.md](../docs/SITE.md) says what every key is,
`site/site.example.json` is the template, `python3 siteconf.py` checks the one in force. No example contains an
account, a partition or a path: the launchers read them from the site file (`examples/site.sh`).

`smoke` and `minimal/dry.sh` need neither model CLI, no login, no library and no library folder (they do not run
`check`). `minimal` and `production` need the folder `ROOT/assets`, which may be empty, and both CLIs with a login
each; before a start `tools/launch.sh POOL check` wants the Codex access token to be valid for 8 more hours and
the Claude login for one more hour, and says `NOT OK` otherwise. A session never gets the real login: each
session home holds a copy of the Codex login with the refresh token blanked, and the node empties it when the
session ends.

### The asset library

Off in all three examples (`assets` is false by default); the folder `ROOT/assets` must exist all the same before
`tools/launch.sh POOL check` passes (see the table above), and nothing creates it for you. To use the library,
fill `ROOT/assets` with
`tools/library_fetch.py`, which downloads, converts with Blender and indexes one item at a time and can be started
again after a stop:

```bash
python3 tools/library_fetch.py ROOT/assets ph:<id> acg:<Id> ...        # or: --list FILE, one item a line
```

- `ph:<id>` is an item of Poly Haven (a model, a texture set or an HDRI), `acg:<Id>` one of ambientCG (Material,
  Atlas, Decal, 3DModel, HDRI). Only these two sites are read; both offer every asset under CC0 1.0. A request
  carries a client name and nothing else.
- It writes `models/`, `pbr/`, `atlas/`, `hdri/`, `thumbs/`, `_meta/`, `index.json`, `hdri_light.json` and contact
  sheets (`sheets/`) into the library.
- The tree ships the fetcher, not a list of items: which items a library holds is the operator's choice. The
  library behind the runs of this release held 1,075 items in 26 GB; its fonts, motion capture and maps of Earth
  and Moon came from other sources and are not fetched by this tool.
- Run it in a batch job (`--streams`, `--jobs`), not on a login node.

## Why a run starts from a clean git checkout

A pool does not run from your checkout. `tools/launch.sh POOL init` takes the commit that is checked out
(`git archive HEAD`), unpacks it beside the checkout as `<checkout>.<pool name>`, and writes the commit and a
digest of its programs into `POOL/install.json`. Every run is then pinned to that digest
(`RUN/release.sha256`), and every node, scheduler and farm worker compares before it touches the run. So the
checkout stays free for further work while a pool runs, and a film can always be traced to the exact programs
that made it. The price: what is not committed is not in the copy. The tree refuses instead of running something
else than you think:

- uncommitted changes at `init`:

      the install has uncommitted changes: commit them or move them aside first

- a pool whose copy was changed after `init` (`tools/launch.sh POOL check`):

      NOT OK install <path> is the one frozen at init (frozen, commit <commit>)

- a node or a worker that finds other programs than the run was made with:

      release mismatch for <run>: expected <digest>, got <digest>
      release mismatch: running code changed on disk, restart this process

To change the code under a pool: commit, make a new pool. The same holds for the site file, which a pool copies
at `init`.

## What bounds the cost

There is no budget in tokens or dollars inside the harness, and no limit on the whole wall time of a pool.
Cost is bounded by counts and clocks, each of them hard:

| What is bounded | By | Where |
|---|---|---|
| how many Codex sessions a run can ever start | the session homes of the run: `--hi N` (authors) and `--med N` (judges and reviewers) of `launch.sh POOL scene ... --hi N --med N`. A run that has none left waits for a person; it does not fail and takes no more | the launch line; `pool/morehomes.py` adds homes on purpose |
| how many sessions a config asks for | `max_packages`, `max_shots`, `shot_cands`, `dp`, `surface`, `motion`, `hard_versions`, `sound_cands`, `sim_cands`, the judge counts (`look_judges`, `pair_judges`, `pilot_close_judges`, ...), `research`, `pilots`, `plan_review`, `closure_sessions` | the config ([docs/CONFIG.md](../docs/CONFIG.md)) |
| how long one session may work | the session clocks: `lead_min`, `build_min`, `light_min`, `r2_min`, `shot_min`, `fix_min`, `sound_min`, `judge_min`, `critic_min`, ...; `time_scale` multiplies them; `topup` and `claude_topup` add passes | the config |
| how many nodes and GPUs the pool may hold | `--max-sess` (session jobs), `--max-farm` (farm jobs), `--farm-gpus` (GPUs for frames), `--max-cpu` (CPU nodes), `--max-gpus` (every GPU of the pool). These count every job the cluster may still hold | the options of `launch.sh POOL supply` |
| GPU hours | the sum over the pool's jobs of GPUs x minutes; a job never lasts longer than the minutes of its kind (site file, `slurm.kinds`), and a node that has nothing left to do leaves by itself | supply options x site file |
| GPU seconds per frame | `budget` (what a lock aims at by shot size), `res`, `frames_total`, `handle` | the config |
| home space | a node takes no session when the home has less than 1 GB free (`PILOT_HOME_MIN_GB`) | environment of the node |
| an account that refuses work (rate limit, spend cap, login ended) | a hold opens by itself, nothing more is ordered for the sessions that wait, and a small probe job asks again; a cap of the provider is never worked around | automatic; `launch.sh POOL pause` opens one by hand |

Tokens do not depend on how many nodes a pool has: they depend on how many sessions the config asks for and how
long each may work. A session uses its clock to the end as a rule, so `count x minutes` is the number to watch.
Measured in this round on scenes of one 10-second take at 960 x 540 (17 runs): an author session of 10 to 25
minutes read 5 to 22 million input tokens, about 98 % of them cached.

## How to stop

| | Command | What it does |
|---|---|---|
| the smoke job, a dry start | `scancel JOBID` | ends the one job; nothing else exists |
| a pool | `tools/launch.sh POOL stop` | writes `POOL/stop.flag`, cancels the pool's jobs; no node is ordered any more; what ran goes back to the queue |
| one kind of session | `tools/launch.sh POOL pause codex "why"` (or `claude`), then `go codex` | no new session of that kind starts until `go`; nothing is written off |
| look | `tools/launch.sh POOL status` | nodes, orders, runs, holds, the last alarms; reads files only |

Nothing is deleted by any of them. To go on after a stop: move `POOL/stop.flag` aside and start the supply again
with the same options; the runs continue where they were. A stopped pool costs nothing; the supply is one light
process on the login node, and it ends by itself within two minutes of the stop.
