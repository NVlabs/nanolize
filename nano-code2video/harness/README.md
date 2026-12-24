# nano code2video harness

**nano code2video harness** turns a text brief into a short film rendered from code. Agents write the Blender scenes, a GPU farm renders every frame, and blind judges choose between the versions.

You describe a scene or a film in a text file. A scheduler, a program and not an agent, splits the work into stages and hands the tasks to fresh sessions of Codex CLI or Claude Code, each in a sandbox on a compute node of a Slurm cluster. They write the Python that builds, lights and films the scene in Blender. Where versions compete, fresh judges see only the pictures and vote blind. The chosen shots are rendered with Cycles and encoded with sound. It scales by the number of sessions and GPU nodes you offer, it aims at footage that looks filmed, and nothing in it is tuned to one subject.

**v0.1.0 Research Preview.** See the [release notes](docs/releases/v0.1.0.md#how-this-release-was-verified) for verification coverage and [results](docs/RESULTS.md) for the conditions of each run. A passing summary can include skipped motion checks. Read the [known limitations](docs/LIMITATIONS.md) before relying on a run and the [notice](NOTICE) for the status of licensing and attribution.

## Quick Start

### Installation

The harness runs on a Slurm cluster with NVIDIA GPU nodes (developed on H100). It needs Git, Python 3, Blender 4.5 LTS, `bwrap` (bubblewrap), a static `ffmpeg`, and the Codex CLI and Claude Code with a login each. Nothing is installed with `pip`.

1. Follow the [standalone checkout instructions](docs/QUICKSTART.md#2-get-the-tree-and-describe-your-site) to put the harness at `ROOT/exp/c2v` and create `ROOT/assets` on shared storage. Run the remaining commands from that standalone checkout. The launcher uses the entire Git repository when it freezes a pool.

2. Describe your cluster in one file. Everything that belongs to one site (Slurm account and partitions, what a node of each kind asks of Slurm, the paths of Blender, `ffmpeg`, `bwrap` and the two CLIs, the two logins, model names) is in `site.json`, which stays untracked:

```bash
cp site/site.example.json site.json              # then replace every <PLACEHOLDER>: docs/SITE.md
python3 siteconf.py                              # checks the file and says which one is in force
```

3. Prove the install without spending anything: jobs for one CPU node, with no model, no login and no GPU.

```bash
tools/job.sh tests/ck.sh $PWD ck "tree_imports tree_names tree_pin"   # a chosen set of tests, in the sandbox
tools/job.sh tools/drystart_job.sh $PWD 40                            # the real start path, stand-in sessions
examples/smoke/start.sh                                               # a whole scene to its film, stand-in sessions
```

`tools/job.sh` is `sbatch` with the account and partitions of the site file. Each log ends with its verdict: `RESULT PASS: ...`, `DRY START PASS`, `SMOKE PASS: ...`.

### Make a scene in four commands

```bash
I=$ROOT/exp/c2v; P=$ROOT/exp/c2vruns/first                                             # the install; a new pool
$I/tools/launch.sh $P init                                                             # freeze the committed install for this pool
$I/tools/launch.sh $P check                                                            # logins, home space, library, Blender, CLIs
$I/tools/launch.sh $P scene marble $I/examples/minimal/minimal.json --hi 30 --med 80   # make the run
$I/tools/launch.sh $P supply $(cat $I/examples/minimal/supply.opts)                    # order one node of 4 GPUs: from here on it spends
```

The first three commands start nothing. `supply` orders GPU nodes, sessions start within minutes, and from then on the run spends model quota and GPU hours. The film lands in `$P/marble/film/` as `film_4k.mp4` and `film_1080.mp4`, with `delivery.json` saying what was delivered and what it lacks. `examples/minimal/start.sh NAME` does the first three commands and prints the fourth.

Watch with `launch.sh $P status`. `pause codex "why"` and `go codex` hold and release one kind of session, `resume RUN` continues a run that waits for a person, and `stop` cancels the pool's jobs. None of these deletes anything. [docs/QUICKSTART.md](docs/QUICKSTART.md) has the whole path: requirements, the site file, what each step costs and how to cap it.

## Examples

Three examples ship with the tree ([examples/README.md](examples/README.md)).

| Example | Needs | Spends | What it makes |
|---|---|---|---|
| [`examples/smoke`](examples/smoke/README.md) | one CPU node; no GPU, no model, no login | 10 to 12 minutes of one 24-core node <!-- VERIFY: to be measured on the final tree --> | one small scene from lead to film with stand-in sessions, a 2-second film of boxes: proves the pipeline end to end |
| [`examples/minimal`](examples/minimal/README.md) | one node of 4 GPUs, both model logins | expected, not measured: 80 to 105 minutes, 6 to 8 GPU hours, 120 to 160 million input tokens of the author model, a few dollars of Claude seats <!-- VERIFY: the minimal example has not been run with real sessions on the release tree --> | a complete film of one 4-second shot with real sessions; `examples/minimal/dry.sh` tries its config first on one GPU without a model |
| [`examples/production`](examples/production/README.md) | as many nodes as you offer; supply lines for 16, 40, 80 and 200 GPUs | grows with the brief and the config, not with the nodes; not run for this release | the tree's defaults, a scene of three shots at 3840×2160; scales with the limits of the supply |

### Showcase films

Three films made with **earlier installs** of this repository, not with this release, and not without people: each row says what was done by hand. Day-by-day accounts and the conditions for reproducing them are in [docs/RESULTS.md](docs/RESULTS.md#showcase-films).

| Film | What it is | Made with | Not one unattended run |
|---|---|---|---|
| Rally take in rain<br>TODO(owner): link | 1 shot, 40 s, 3840×2160 | install of commit `eaa717dbd0e8` (2026-12-21); 553 model sessions; 1,917 min from start to finish, 1,080 of them in the stages kept; 91.3 GPU hours of rendering | two holds by hand (477 and 25 min); the set corrected outside the scheduler twice; stage `4-shots` redone twice; a second master rendered and cut by hand |
| Apollo 11, launch to landing<br>TODO(owner): link | 10 scenes, 208.4 s (first master) | install of commit `5bcd4ee23171` (2026-12-20); 10,006 model sessions; 899.2 min, of which 152.6 paused; 372.1 GPU hours allocated, 58.5 rendering | paused and resumed by hand; stage `3-edit` redone by hand; a repaired master (232.4 s) was joined by hand from four more pools and hand renders |
| Concorde and the 1973 eclipse<br>TODO(owner): link | 44 clips, 188.7 s | a revision of a film from an earlier generation of the harness, by installs of commits `fe832d3eaa95` and `ab6cb6714ccf` (2026-12-21); 207.2 + 134.7 min; 958 + 217 model sessions | plan, captions and settings edited by hand; two redos by hand; a sound track laid on by hand |

All three need assets that are not part of this repository. TODO(owner): which master of the rally and Apollo
films is shown.

<details>
<summary>How a scene is made: the stages</summary>

| Stage | What happens |
|---|---|
| `0-ref` | with `research`: research sessions with the web make the reference pack every later session reads |
| `1-lead` | one lead writes the story, the shot contracts, a blockout with the cameras and the work packages |
| `2-build` | one builder per package; beside them lighting proposals, camera proposals (`dp`) and sound |
| `3-look` | an integrator makes the packages load together; a blind vote picks the lighting |
| `4-shots` | a second round per package; several candidates per shot; a blind vote picks one |
| `4-owner` | with `owner_rounds`: a finding of the review goes back to the author of the package that caused it |
| `5-fix` | one fix session per chosen shot repairs what the review found |
| `6-farm` | every frame of every chosen shot is rendered |
| `6b-qc` | a quality check reads the rendered frames; with `qc_act` what it finds is acted on |
| `7-film` | sound is joined; `film_4k.mp4` and `film_1080.mp4` are encoded and read back |

A film of several scenes adds a showrunner (`1-show`), one scheduler per scene (`2-scenes`), an optional editor (`3-edit`) and the cut with its judges (`3-cut`). [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) shows how the parts fit.

</details>

## Where things are

Start at `tools/launch.sh`, the entry point of a pool. The root holds the documents, the scheduler of a scene and the few commands an operator types; every other program sits in a folder named for what it does. The programs keep flat import names (`import lib`), which `c2vtree.py` resolves, and a pool's frozen copy of the install has the same layout.

| Where | What is there |
|---|---|
| `tools/` | **the entry point**, `launch.sh` (`init`, `check`, `scene`, `film`, `supply`, `status`, `pause`, `go`, `resume`, `stop`); `job.sh`, which submits the job scripts beside it with the values of the site file; `library_fetch.py`, the fetcher of the asset library; `release/`, the release tooling |
| `examples/` | three ways in: `smoke` (no GPU, no model), `minimal` (one node of 4 GPUs), `production`; start scripts, configs, supply options |
| `site/` | `site.example.json`, the template of the site file |
| `docs/` | the pages listed under [Documentation](#documentation); `MAP.md` has every program in one line |
| root, commands | `sched.py`, the driver of one scene; what an operator types on the install of a pool: `records.py`, `report.py`, `poolreport.py`, `usage.py`, `gate.py`, `redo.py`, `restart.sh`; `siteconf.py`, which reads and checks the site file; `configref.py`, which checks the settings reference; `c2vtree.py`, which finds the programs of the eight folders from `pool/` to `filmwork/` |
| root, texts | `SCENE.md`, the text every scene session receives; `README.md`, `CHANGELOG.md`, `VERSION`, `NOTICE`, `THIRD_PARTY_LICENSES.md`, `.gitignore` |
| `pool/` | making and feeding a pool, on the login node: `supply.py` orders and releases Slurm nodes; `mkrun.py` validates a config and makes, pins and registers a run; `release.py` identifies an install by its content; more session homes, launch profiles, notes for the operator |
| `node/` | what a compute node runs: `head.sh`, the script a Slurm job starts with; `agent.py`, the node agent; `box.sh`, the sandbox around every session and every Blender task; `pworker.py`, the farm worker; holds, session homes, idle capacity, the bodies of single jobs |
| `drivers/` | the other drivers a run can be given: `film.py` runs a film of several scenes; the others each do one job around a scene, such as a long take, a second version, another view, a repeated lock, a proof of motion or a comparison (`take.py`, `second.py`, `variant.py`, `relock.py`, `proofrun.py`, `relook.py`, `compare.py`, `dnexp.py`, `hero.py`, `adopt.py`, `refonly.py`) |
| `common/` | what the drivers and the nodes share: `lib.py` (lease, journal, sessions, task queue, ballots), `fq.py` (the frame queue), `ask.py` (blind votes), farm prices, evidence, failures |
| `stages/` | parts of the scene stages |
| `lanework/` | the lanes: simulation, sound, media, figure plan; the contracts of the optional lanes; the look on farm frames |
| `checks/` | reviews, versions, closure, owner rounds, quality checks |
| `filmwork/` | timeline, master, delivery and revision of a film |
| `kit/` | what a session sees as `~/kit`: helpers, craft cards, facts about the machine |
| `roles/` | the prompts: one text per role |
| `judge/` | judge texts and answer schemas |
| `scenes/` | example briefs of scenes |
| `films/` | example briefs of films |
| `trials/` | the short scene, its supply options, the dry-start configs, `estimate.py` |
| `tests/` | `ck.sh` and the tests (`core/`, `more/`) |
| `hero/` | the close-shot experiment |

## Configuration

Two files. The **site file** says where things are on your cluster ([docs/SITE.md](docs/SITE.md)). A **run config** is one JSON file given to `launch.sh POOL scene NAME CONFIG.json`; it holds only what differs from the defaults, and a key that no program reads is refused. [docs/CONFIG.md](docs/CONFIG.md) lists every key, environment variable and supply option.

| Key | Default | Meaning |
|---|---|---|
| `scene` | `scenes/corner.md` | path of the scene's brief, a text file |
| `mode` | `team` | `team`: lead, builders, lighting, shots, votes. `solo`: one session makes the scene alone |
| `res` | `[3840, 2160]` | width and height of the final frames |
| `max_shots`, `min_shots` | `3`, `3` | most and fewest shots the lead may plan |
| `frames_total` | none | frames of all shots together |
| `shot_cands` | `2` | candidates per shot |
| `research`, `assets` | off | stage `0-ref`; the asset library may be used |
| `fable` | on | Claude sessions work beside Codex; off: Codex only |
| `profile` | `base` | `film`: one word turns on the checks that act; the start lists the ones left off |

How much runs at once is set by the options of `supply`, not by the config: `--max-sess`, `--max-farm`, `--farm-gpus` and `--max-gpus` are hard limits.

**Recommended:** the defaults, with `"profile": "film"` for a film ([docs/PROFILES.md](docs/PROFILES.md)). Two options that are off by default have evidence from inside real runs: `hard_versions` (several versions of a hard package, one chosen blind) and `lock_queue` (the pictures of a lock shared with idle farm GPUs).

**Experimental:** every other optional ability. All are off unless their key is set, and several have no evidence of a gain yet; [docs/LIMITATIONS.md](docs/LIMITATIONS.md#experimental-options) has the table with what each one showed in real runs.

## Documentation

| Guide | Description |
|---|---|
| [Quick start](docs/QUICKSTART.md) | from nothing to a first film: requirements, site file, smoke test, minimal example, production settings, cost and how to cap it |
| [Architecture](docs/ARCHITECTURE.md) | pool, supply, node agent, scheduler, stages, lanes, sandbox, judges, locks, farm, proof, records |
| [Results](docs/RESULTS.md) | 17 measured runs on four briefs, blind votes, what the data shows; the showcase films and how they were made |
| [Limitations](docs/LIMITATIONS.md) | what does not work, what is not proven, which options are experimental |
| [Site file](docs/SITE.md), [settings](docs/CONFIG.md) | what belongs to your cluster; every config key, environment variable and supply option |
| [Program map](docs/MAP.md) | every program in one line, by group; who imports it and who names it |
| [Films](docs/FILM.md), [farm](docs/FARM.md), [lanes](docs/LANES.md) | a film of several scenes and its revision; what frames cost; graphics, design sequences, archive material, people |
| [Other views](docs/VARIANT.md), [proof](docs/PROOF.md) | a finished scene again with one thing changed; evidence that motion comes from data |
| [Lock queue](docs/FLOW.md), [owner rounds](docs/OWNER.md), [motion review](docs/TIME.md), [photographic reading](docs/PHOTO.md) | `lock_queue`; `owner_rounds`; `motion_review`, `time_preview_min`; `photo_floor` |
| [Library supply](docs/SUPPLY.md), [texture](docs/TEXTURE.md), [texels](docs/TEXELS.md), [recorded effects](docs/FOLEY.md) | `asset_scout`, `asset_supply`, `asset_ledger`; `texture_check`; `texel_check`; `sound_library` |
| [Launch profiles](docs/PROFILES.md), [operator commands](docs/RELOCK.md), [second version](docs/SECOND.md), [short-scene trial](docs/TRIAL.md) | `profile`, `accept_off`; `drivers/take.py --locks --only`; `drivers/second.py`; an estimate for a three-shot scene |
| [Changelog](CHANGELOG.md), [release notes](docs/releases/v0.1.0.md) | what is in v0.1.0, what is experimental, known issues |

## Tests

The tests run in the sandbox on a compute node, never on the login node: 477 tests in `tests/core/` and `tests/more/`, one line per test, the verdict last. A job runs the tests it is given by name, one after another:

```bash
tools/job.sh tests/ck.sh $PWD ck "tree_imports tree_names tree_pin"
```

Without a list the job takes every test, and one job cannot finish them: its loop is stopped after 3300 s, and the suite is more than seven hours of test time. Run the whole suite as several jobs side by side, each with its share of the names (about 16 nodes of 64 CPUs for 20 minutes in the runs that checked the release candidate). Two tests, `pool_hold` and `pool_records`, expect a node without a visible GPU. [docs/QUICKSTART.md](docs/QUICKSTART.md#3-prove-the-install-without-spending-anything) has the details.

The dry start runs the real start path (`tools/launch.sh`, the supply, a node, the scheduler, the real sandbox) with stand-in sessions and Blender on the CPU, up to the opening of the farm. It takes a limit in minutes and a config from `trials/dry*.json`:

```bash
tools/job.sh tools/drystart_job.sh $PWD 60 trials/dry_take.json
```

## How to contribute

TODO(owner): whether issues and pull requests are open, and the contact.

Every new behaviour gets a config key and stays off unless the key is set; a test shows that with the key off the tasks and prompts are unchanged, for example `tests/more/gfx_off.py`. Run the tests and a dry start, commit before `launch.sh POOL init`, and keep the two checked references in step:

```bash
python3 configref.py      # docs/CONFIG.md against the code; --update rewrites it
python3 docs/mapref.py    # docs/MAP.md against the programs; --update regenerates it
```

A claim about picture quality needs more than one run per arm, or a comparison inside one run ([docs/RESULTS.md](docs/RESULTS.md#what-the-data-shows)).

## License

TODO(owner): the licence. Until this line is replaced, no licence is granted. What the tree uses from others is listed in [NOTICE](NOTICE) and [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

## Acknowledgement

- Blender and Cycles: every scene is built and rendered with Blender 4.5 LTS.
- Codex CLI and Claude Code: every session is one of the two.
- bubblewrap and ffmpeg: the sandbox, and the encoding of the masters.
- Poly Haven and ambientCG: `tools/library_fetch.py` fills the asset library from them; both offer their assets under CC0 1.0.

TODO(owner): authors, affiliation and how to cite.
