# The site file

Everything that belongs to one cluster and one account is in one JSON file: the Slurm account and partitions, the
time limits of node orders, where Blender, ffmpeg, bubblewrap and the model CLIs are, the logins, and the default
models. No program has a built-in value for any of it. Without the file, or with a key missing, every program that
needs a site value stops with one message that says what to create.

## Where it is

1. the path in the environment variable `C2V_SITE`, else
2. `site.json` at the root of the checkout (beside `siteconf.py`). The file is not tracked by git (`.gitignore`), so a
   checkout that has it is still clean for `tools/launch.sh POOL init`.

To make one:

    cp site/site.example.json site.json        # then replace every <PLACEHOLDER>
    python3 siteconf.py                        # checks it: "site file ...: ok", or what is wrong

The template is refused as it is: a value that still holds a `<PLACEHOLDER>` is an error. A key that is not listed
below is an error too (a misspelt key would otherwise do nothing). Keys whose name begins with `_` are notes for
people and are not read. A path may begin with `~`: it is the home of whoever runs the program.

`python3 siteconf.py` checks only the shape of the file. Whether the paths exist is looked at by
`tools/launch.sh POOL check`, on the machine where it runs.

## What must be on the cluster

- Slurm (`sbatch`, `squeue`, `scancel` on the login node) and nodes with NVIDIA GPUs that Cycles can use with CUDA.
- A filesystem that the login node and the compute nodes share, for the checkout, the pools and Blender.
- `python3` (3.8 or newer) on the login node and on the compute nodes: the shell programs call it to read the site
  file. Everything else on a node runs with Blender's own Python.
- A folder `/home` on the compute nodes: the sandbox puts an empty one in its place and makes the session's home
  `/home/c2v` in it. That name is a constant of the tree (roles and kit texts name it), not a setting.
- The folder shape `ROOT/exp/NAME` for the checkout: the asset library is looked for at `ROOT/assets`, pools are made
  at `ROOT/exp/NAMEruns/`, test and dry-start results at `ROOT/exp/v4ck/`. The variables `C2V_ROOT` and `BOX_ASSETS`
  (docs/CONFIG.md) move the last two.

## The keys

| key | what it is | example | without it, or wrong |
|---|---|---|---|
| `slurm.account` | the account every job is charged to (`sbatch -A`) | `"my_project"` | no node can be ordered: `sbatch` refuses every order of the supply and every job of `tools/job.sh` |
| `slurm.cpu_partitions` | partitions for jobs without a GPU, comma-separated: the probe that asks an account again while a hold is open, and the job scripts sent by `tools/job.sh` | `"cpu,short"` | a hold is never lifted by its probe; tests and dry starts cannot be submitted |
| `slurm.kinds` | for each of the 17 kinds of node (below): `request`, the `sbatch` options of one node of that kind (partitions, GPUs, CPUs, memory), and `minutes`, the longest time such a job may ask for | `{"gpu8": {"request": "-p gpu --gres=gpu:8 -c 64 --mem=400G", "minutes": 120}, ...}` | a kind that is missing stops every program; a request the cluster refuses makes the supply try that kind again later and use the other kinds meanwhile |
| `slurm.clock` | a file on a filesystem the login node sees. Every supply of the account takes turns on it, so that requests to the scheduler stay 2.2 s apart; the folder beside it also paces session starts across pools. Its folder must exist and be writable. `SUPPLY_STAMP` overrides it | `"/shared/me/c2v/.last_slurm_request"` | the supply cannot make a request |
| `slurm.job_logs` | the folder for the output files of test and dry-start jobs (`tools/job.sh` makes it) | `"/shared/me/c2v/job-logs"` | those jobs have nowhere to write |
| `blender.dir` | the folder of Blender 4.5 LTS: it holds the program `blender` and the folder `4.5/`. Its Python (`4.5/python/bin/python3.11`, with numpy) runs the node agent, the schedulers and the tools on the nodes; sessions see the folder as `~/blender` | `"/shared/apps/blender-4.5.17"` | no node starts (`node/head.sh` finds no Python); no render |
| `blender.gpu_cache` | a writable folder on the shared filesystem; the render workers keep their GPU compute cache in `ComputeCache/` below it | `"/shared/me/c2v/gpu-cache"` | farm workers fail to start (the folder is bound into their sandbox) |
| `tools.ffmpeg` | a static ffmpeg binary. The schedulers use it and sessions see it as `~/bin/ffmpeg` | `"/shared/apps/ffmpeg/ffmpeg"` | the programs fall back to `ffmpeg` on the `PATH` where they can; sessions have no `~/bin/ffmpeg` |
| `tools.codex_package` | the platform folder inside the Codex CLI npm package, the one that holds `bin/`, `codex-path/` and `codex-resources/`. Sessions see it as `~/codex` | `"~/.npm-global/lib/node_modules/@openai/codex/node_modules/@openai/codex-linux-x64/vendor/x86_64-unknown-linux-musl"` | the sandbox does not start |
| `tools.bwrap` | the bubblewrap binary that makes the sandbox of every session, code task and farm worker. The Codex package ships one in `codex-resources/bwrap`; a system `bwrap` works as well | `"/usr/bin/bwrap"` | nothing runs on a node |
| `tools.claude` | the Claude Code binary, or a link to it. Sessions see it as `~/bin/claude` | `"~/.local/bin/claude"` | Claude sessions cannot start (a run with `fable: false` needs none) |
| `tools.notes` | optional. A program that posts a note to the pool's owner: it is called with the text as its one argument and prints `ok`. Empty: nothing is posted | `""` | notes about holds, alarms and finished films stay in the pool's files |
| `logins.codex` | the `auth.json` of the Codex login. Each session home gets a copy with the refresh token blanked | `"~/.codex/auth.json"` | runs cannot be made (`pool/mkrun.py` stops; `--no-auth` makes empty homes for dry starts) |
| `logins.claude` | the `.credentials.json` of the Claude login. Each Claude session gets a copy with the refresh token blanked; its expiry time decides whether a session may start. `PILOT_CLAUDE_LOGIN` overrides the file read for the expiry | `"~/.claude/.credentials.json"` | Claude sessions wait behind a hold |
| `home` | the real home folder of the account, written out as an absolute path (`~` would be read as the home of each process that asks, and a process with a made-up `HOME`, a test for one, would look at another folder). The sandbox hides it from every session wherever it is (all of `/home` is hidden anyway; a home elsewhere, or one that is a link to elsewhere, gets an empty folder in its place). Its free space is watched: nothing writes there, and a node takes no session when under 1 GB is free (`PILOT_HOME_MIN_GB`) | `"/users/me"` | the watch is silent; a real home outside `/home` that is not the folder named here stays readable for the sessions (logins, keys) unless `box.hide` covers it |
| `box.hide` | a list of folders that sessions must not see, besides `/home` and the real home (`home`), which the sandbox hides itself: the shared filesystems. A folder that does not exist on a node is skipped | `["/shared", "/scratch"]` | with an empty list sessions can read whatever the account can read on those filesystems |
| `box.aliases` | optional (left out: none). Earlier names of the session's home, each a folder below `/home`: the sandbox shows `/home/c2v` under these names as well (a link). It is for continuing (adopt, revise, relook) scenes that an install delivered when the session's home had another name: their code and their files name the kit and the assets by that path. A new site needs none | `[]` | such scenes cannot be continued: their modules do not find the kit or the assets |
| `models.codex` | the model of the Codex sessions when a run names none (`pool/mkrun.py --model`), and of the probe of a hold | `"gpt-..."` | — |
| `models.claude` | the model of the Claude sessions when a task names none, and of the probe of a hold | `"claude-..."` | — |

### The kinds of node (`slurm.kinds`)

The supply orders nodes by kind (`pool/supply.py`). The names are the program's: options such as `--sess-kind gpu8i:1,gpu8L:1`
and the order of the farm shapes use them. What a kind asks of Slurm is the site's.

| kinds | used for | the request must ask for |
|---|---|---|
| `gpu8`, `gpu4` | sessions, short jobs offered to every GPU partition | 8, 4 GPUs |
| `gpu8L`, `gpu4L` | sessions that need a long node: the long partitions only | 8, 4 GPUs |
| `gpu8i`, `gpu4i` | sessions, the partition for interactive work (it often starts a long node soonest) | 8, 4 GPUs |
| `farm8`, `farm4`, `farm2` | frames only, any partition, may be preempted | 8, 4, 2 GPUs |
| `farmA8`, `farmA4`, `farmA2` | frames only, every partition at once | 8, 4, 2 GPUs |
| `farmL8`, `farmL4`, `farmL2`, `farmL1` | frames only, the long partitions alone (for when the short one is at its limit of nodes per user) | 8, 4, 2, 1 GPUs |
| `cpu` | judges, reviewers, sound, schedulers | no GPU |

A cluster with one GPU partition gives every GPU kind the same partition. A cluster whose nodes have fewer than
eight GPUs cannot serve the kinds of eight: give them a request the cluster accepts (the supply counts the GPUs of
the name, so the node should have them), or leave them out of `--sess-kind` and `--farm-shapes`. `minutes` is the
most a job of that kind asks for; the supply asks for less when less is needed.

Nothing checks that a request asks for the GPUs of its kind: the supply plans with the number in the name
(`gpu8*` and `farm*8` 8, `gpu4*` and `farm*4` 4, `farm*2` 2, `farmL1` 1, `cpu` 0), whatever the node then has.

## A pool keeps its site

`tools/launch.sh POOL init` copies the site file in force into the pool's frozen install (`INSTALL-COPY/site.json`)
and writes its digest (`site`, a SHA-256) into `POOL/install.json`. Every later command of that pool, its supply and
the nodes it orders read the copy. `launch.sh POOL check` says whether the copy is still the recorded one, and a node
that finds another site file in force than the one recorded leaves at once with a message. To change a value for a
pool that exists, make a new pool. `init --live` runs from the checkout itself and wants the file at
`CHECKOUT/site.json`.

## Who reads it

- **Tools on the login node** (`tools/launch.sh`, `pool/mkrun.py`, `pool/supply.py`, `node/hold.py`, `pool/notify.py`): `import siteconf`.
- **Job scripts** (`tests/ck.sh`, `tools/drystart_job.sh`, `tools/recut_job.sh`, ...): a batch script cannot read a
  file in its `#SBATCH` lines, so they carry no account and no partition. Submit them with
  `tools/job.sh [sbatch options] SCRIPT [ARGS...]`, which adds `-A`, `-p` and the log folder from the site file
  (`tools/job.sh --print ...` shows the line). Inside, they take the nodes' Python from the site file.
- **Nodes** (`node/head.sh`, `node/agent.py`): the supply orders them with the environment of its own process, and the install
  it names holds the pool's copy.
- **The sandbox** (`node/box.sh`): reads the site file for what it shows a session (`~/blender`, `~/codex`, `~/bin/ffmpeg`,
  `~/bin/claude`) and what it hides.
- **Sessions** need nothing of it: inside the sandbox every path is under `/home/c2v`, the same on every site, and
  the site file is not visible there.
- **Tests** (`tests/ck.sh`): the sandbox of the tests clears the environment, so `ck.sh` copies the site file in
  force to the copied tree and the test loop names it in `C2V_SITE`.

`python3 siteconf.py sh` prints the values as shell assignments, `python3 siteconf.py digest` the digest,
`python3 siteconf.py path` the file in force.
