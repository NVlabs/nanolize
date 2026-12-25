# nano code2video harness

Turn a written scene brief into a film rendered from Python code. A scheduler assigns work to coding agents on a Slurm cluster. Agents build and light Blender scenes, propose camera angles and review competing shots. Blender Cycles renders the selected frames, and FFmpeg combines them with the soundtrack.

**v0.1.0 research preview** · [First run](#quick-start) · [Results](docs/RESULTS.md) · [Known limitations](docs/LIMITATIONS.md) · [Verification](docs/releases/v0.1.0.md#how-this-release-was-verified) · [Apache-2.0](LICENSE)

Choose how many sessions and GPUs can run at once. More workers can build assets and render frames in parallel. Planning, shot selection and review still take place in sequence. The [architecture guide](docs/ARCHITECTURE.md) explains how the scheduler handles these dependencies.

## Quick Start

Start with a CPU smoke test. It runs the scheduler, sandbox, renderer and encoder with stand-in agents. You can check the installation before spending model credits or reserving GPUs.

### Tested Blender environment

We tested the GPU rendering path with **Blender 4.5.17 LTS** on a Linux x86-64 Slurm cluster. Blender ran in background mode with Cycles using CUDA on NVIDIA H100 80 GB HBM3 GPUs. The tested build (`2f5ec98689b8`) bundles Python 3.11.15 and NumPy 1.26.4.

The [CPU smoke test](examples/smoke/README.md) applies a [temporary patch](examples/smoke/cpu-render.patch) to a separate checkout. The standard [render setup](kit/cuda_setup.py) requires a CUDA device. Other Blender versions and GPU backends remain untested.

### Installation

You need a Linux Slurm cluster, shared storage, Git with `subtree`, Python 3, Blender 4.5 LTS, bubblewrap and a static FFmpeg build. The sandbox also mounts the Codex package directory. Real model sessions use NVIDIA GPUs and authenticated model CLIs. See the [requirements](docs/QUICKSTART.md#1-what-you-need).

1. [Extract a standalone Git checkout](docs/QUICKSTART.md#2-get-the-tree-and-describe-your-site) into `$ROOT/exp/c2v`. The launcher snapshots the whole repository. Keep the checkout clean and create `$ROOT/assets`, even if it stays empty.
2. In that checkout, copy the template once with `cp site/site.example.json site.json`. Edit [the site settings](docs/SITE.md) for your cluster. Check `box.hide` carefully because it controls which shared paths agents can read. Keep `site.json` private.
3. Validate the configuration and submit one CPU job.

```bash
python3 siteconf.py && examples/smoke/start.sh
```

The first command validates the configuration format. The second prints a Slurm job ID, a log path and the output path. Wait for **`SMOKE PASS`** in the log, then open `film_1080.mp4`. Expect a short scene of boxes. A previous CPU run took about 11 minutes after scheduling. The [smoke test](examples/smoke/README.md) checks the pipeline. A real run lets you assess model access and visual quality.

### Make your first scene

The [minimal example](examples/minimal/README.md) asks for one four-second shot of a glass marble rolling across a desk at 960 × 540. Configure both Codex CLI and Claude Code logins, then choose a new pool name.

```bash
examples/minimal/start.sh first
```

This prepares the run and prints a cost estimate and a `supply` command. **Running that command starts model sessions and requests up to four GPUs.** Set spending limits on your model accounts first. The harness caps concurrency but has no dollar or token budget. Use the printed command to continue the existing pool.

```bash
P="$ROOT/exp/c2vruns/first"
tools/launch.sh "$P" status
tail -f "$P/marble/sched.log"
```

The films appear under `$P/marble/film/`. The file named `film_4k.mp4` uses the configured resolution, 960 × 540 in this example. If `delivery.json` is present, check it for outstanding issues. To cancel this pool’s jobs, run `tools/launch.sh "$P" stop`.

> **Review the motion checks.** A passing summary can include skipped comparisons. Look for `not checked` and `NO VERDICT` in `PROOF.md`. A finding marked `DATA FIXED` can remain unresolved because the underlying motion was locked. See [known problems](docs/LIMITATIONS.md#known-problems).

## Examples

| Example | What it exercises | Resources |
|---|---|---|
| [Smoke](examples/smoke/README.md) | A short scene with stand-in agents | One 24-core CPU job, no model calls |
| [Minimal](examples/minimal/README.md) | A complete shot with real agents | One four-GPU node, estimated 80–105 minutes and 5–8 allocated GPU hours, plus model usage |
| [Production](examples/production/README.md) | A three-shot 3840 × 2160 scene | Choose a cluster limit and [estimate the cost](docs/QUICKSTART.md#6-what-it-costs) before launch |

The [17 development runs](docs/RESULTS.md#the-17-runs) used four briefs and earlier versions of the harness. Fifteen runs delivered without operator intervention. The [comparison results](docs/RESULTS.md#what-the-data-shows) explain why a single pair of runs is weak evidence for a visual improvement.

### Showcase films

These earlier productions used external assets and manual edits. The links below document the individual runs, including the points where an operator intervened.

| Production | What the run records show |
|---|---|
| [Rally in the Rain](docs/RESULTS.md#rally-a-40-second-take-in-rain) | A 40-second continuous shot. The team corrected the set and produced a second cut outside the scheduler. |
| [Apollo 11](docs/RESULTS.md#apollo-11-launch-to-landing) | Ten scenes and a 208.4-second first cut. Additional renders and editing produced a 232.4-second master. |
| [Concorde and the 1973 eclipse](docs/RESULTS.md#concorde-chasing-the-eclipse-of-1973) | A revision of an earlier film. An editor adjusted the captions, soundtrack and cut points. |

<details>
<summary>How the scheduler makes a scene</summary>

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

Start with [`tools/launch.sh`](tools/launch.sh) for pool commands and [`sched.py`](sched.py) for the life of a scene. The [program map](docs/MAP.md) traces imports and callers.

<details>
<summary>Browse the repository by task</summary>

| Where | What is there |
|---|---|
| `tools/` | **the entry point**, `launch.sh` (`init`, `check`, `scene`, `film`, `supply`, `status`, `pause`, `go`, `resume`, `stop`); `job.sh`, which submits the job scripts beside it with the values of the site file; `library_fetch.py`, the fetcher of the asset library; `release/`, the release tooling |
| `examples/` | three ways in: `smoke` (no GPU, no model), `minimal` (one node of 4 GPUs), `production`; start scripts, configs, supply options |
| `site/` | `site.example.json`, the template of the site file |
| `docs/` | the pages listed under [Documentation](#documentation); `MAP.md` has every program in one line |
| root, commands | `sched.py`, the driver of one scene; what an operator types on the install of a pool: `records.py`, `report.py`, `poolreport.py`, `usage.py`, `gate.py`, `redo.py`, `restart.sh`; `siteconf.py`, which reads and checks the site file; `configref.py`, which checks the settings reference; `c2vtree.py`, which finds the programs of the eight folders from `pool/` to `filmwork/` |
| root, texts | `SCENE.md`, the text every scene session receives; `README.md`, `CHANGELOG.md`, `VERSION`, `LICENSE`, `NOTICE`, `THIRD_PARTY_LICENSES.md`, `.gitignore` |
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

</details>

## Configuration

The [site file](docs/SITE.md) describes your cluster. The [run configuration](docs/CONFIG.md) specifies the scene and overrides defaults. The launcher rejects unknown keys. Start with [`minimal.json`](examples/minimal/minimal.json) and its [brief](examples/minimal/brief.md).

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

The `supply` options `--max-sess`, `--max-farm`, `--farm-gpus` and `--max-gpus` bound parallel work. Use [launch profiles](docs/PROFILES.md) to choose which checks can take action. For example, `"profile": "film"` enables additional checks.

Two optional settings have evidence from individual runs. `hard_versions` compares competing versions of difficult assets. `lock_queue` shares preview rendering with idle workers. Review the [experimental options](docs/LIMITATIONS.md#experimental-options) before changing defaults.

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

From the standalone checkout, submit the three layout checks and a separate dry start. Each command requests one Slurm CPU job.

```bash
tools/job.sh tests/ck.sh "$PWD" ck "tree_imports tree_names tree_pin"
tools/job.sh tools/drystart_job.sh "$PWD" 40
```

Look for `RESULT PASS` and `DRY START PASS` in the respective job logs. The full suite includes 477 tests and requires several jobs. Two tests require a node with no visible GPU. See [test selection and limits](docs/QUICKSTART.md#3-run-the-cpu-checks).

## How to contribute

Include the commit, the smallest brief that reproduces the problem, the stage that failed and the expected outcome. Remove credentials, account names and private paths. Keep site files, session homes and raw run logs out of public reports.

Guard new behavior with a setting that defaults to off. Add a regression test that checks the existing prompts and tasks with the setting off, as in [`gfx_off.py`](tests/more/gfx_off.py). For visual changes, include repeated trials or a [comparison within a run](docs/RESULTS.md#what-the-data-shows).

Check the configuration reference and program map from the standalone checkout.

```bash
python3 configref.py
python3 docs/mapref.py
```

## License

Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.

The nano code2video harness is licensed under the [Apache License 2.0](LICENSE). Bundled assets retain their own terms. See [NOTICE](NOTICE) for attribution and [third-party licenses](THIRD_PARTY_LICENSES.md) for details about assets and external software, including Blender.

Every source file carries the copyright line above and `SPDX-License-Identifier: Apache-2.0` at its head. A new source file starts with the same two lines.

## Acknowledgements

The harness uses Blender and Cycles for rendering, FFmpeg for encoding, bubblewrap for isolation, and Codex CLI and Claude Code for model sessions. [Poly Haven](https://polyhaven.com/) and [ambientCG](https://ambientcg.com/) provide assets for the optional library.
