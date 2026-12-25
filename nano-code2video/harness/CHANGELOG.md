# Changelog

All notable changes to this project are written down in this file. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html). While the major version is 0, any release may change
settings, file formats and prompts.

## Unreleased

### v0.1.0 research preview

See the [draft release notes](docs/releases/v0.1.0.md) for scope, known issues and verification status.

### Added

- The harness: a scheduler for one scene (`sched.py`) and for a film of several scenes (`drivers/film.py`), the node
  supply for Slurm (`pool/supply.py`), the node agent (`node/agent.py`), the bubblewrap sandbox around every session and
  every Blender task (`node/box.sh`), the frame farm (`common/fq.py`, `node/pworker.py`), blind votes with receipts, identical-pair
  handling and control pairs (`common/ask.py`), holds for accounts that refuse work (`node/hold.py`), gates that stop a run
  to wait for a person (`gate.py`), and the records and reports of a run (`records.py`, `report.py`,
  `poolreport.py`, `usage.py`).
- `tools/launch.sh`, the entry point of a pool: `init`, `check`, `scene`, `film`, `supply`, `status`, `pause`,
  `go`, `resume`, `stop`. A pool runs from a frozen copy of one commit, and every run is pinned to its digests.
- The kit that sessions see (`kit/`), the role and judge texts (`roles/`, `judge/`), and `SCENE.md`, the text
  every scene session receives.
- A site file for everything that belongs to one cluster and one account (`site/site.example.json`,
  `siteconf.py`, [docs/SITE.md](docs/SITE.md)), and `tools/job.sh`, which submits the job scripts with its values.
- Three examples: `examples/smoke` (no GPU, no model), `examples/minimal` (one node of 4 GPUs), `examples/production`.
- Documents: [README.md](README.md), [docs/QUICKSTART.md](docs/QUICKSTART.md),
  [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/RESULTS.md](docs/RESULTS.md),
  [docs/LIMITATIONS.md](docs/LIMITATIONS.md), beside the reference pages
  [docs/CONFIG.md](docs/CONFIG.md) and [docs/MAP.md](docs/MAP.md) and the guides of the single abilities.
- 477 tests in `tests/core/` and `tests/more/`, run in the sandbox by Slurm jobs (`tests/ck.sh` runs the tests
  it is given, one after another; the whole suite needs several jobs side by side), and
  the dry start, which rehearses the real start path with stand-in sessions (`tools/drystart_job.sh`).
- A standalone [Apache-2.0 license](LICENSE), [copyright and asset notices](NOTICE), [third-party terms](THIRD_PARTY_LICENSES.md), `VERSION` and release tooling in `tools/release/`.
- The NVIDIA copyright line and `SPDX-License-Identifier: Apache-2.0` at the head of every source file: the
  Python and shell programs, the scripts of the two pages and the pages themselves.

### Experimental

Off unless their config key is set. What each one showed in real runs is in
[docs/LIMITATIONS.md](docs/LIMITATIONS.md#experimental-options).

- `hard_versions`, `lock_queue`: supported by evidence inside real runs; off by default.
- `owner_rounds`, `compose`, `medium` with `medium_repairs`, `figure_kit`, `frame_tiles`, `outcome_notes`,
  `asset_scout`, `asset_supply`, `asset_ledger`, `texture_check`, `texel_check`, `sim_cands` with
  `motion_review`, `time_preview_min`, `photo_floor`, `sound_library`, `profile` and `accept_off`.
- Operator commands `redo.py --from 5-fix`, `drivers/take.py --locks --only`, `drivers/second.py`.
- The film lanes of [docs/LANES.md](docs/LANES.md) (graphics on the picture, design sequences, archive
  material, people) and the other views of [docs/VARIANT.md](docs/VARIANT.md).

### Changed since the trees the published results were measured on

The runs in [docs/RESULTS.md](docs/RESULTS.md) were made on development snapshots before this release. Between
them and v0.1.0:

- The repository layout was reorganised. The programs moved from the root into
  folders by what they do (`pool/`, `node/`, `drivers/`, `common/`, `stages/`, `lanework/`, `filmwork/`,
  `checks/`). The root retains the documents, license, `sched.py`, `siteconf.py`,
  `c2vtree.py` and the commands an operator types. Every program keeps its flat import name through
  `c2vtree.py`. The commands of the Quick Start, paths inside the sandbox, file names in a run, config keys and
  prompts are unchanged; a program that moved is started by its new path. [docs/MAP.md](docs/MAP.md) has the
  place of every program.
- Machine-specific constants moved from the code into the site file. The home folder inside the sandbox is the
  constant `/home/c2v`.
- A medium whose coarse motion is refused is repaired in a small author session before the plan is discarded
  (`medium_repairs`, default 2; 0 restores the earlier behaviour). Only reached with `medium` on.
- With `compose` and `owner_rounds` both on, the lock made in an owner round gets its assembled-geometry
  measurement before it is judged. Only reached with both on.

### Known issues

See [docs/LIMITATIONS.md](docs/LIMITATIONS.md). In short: results are from one cluster; the picture does not
yet pass for camera footage; two runs of one config differ more than configs do; a one-shot scene is bound by
five sessions in series and by locks that render on one GPU.
