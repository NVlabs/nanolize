<p align="center">
  <picture><source
    media="(max-width: 515px), (min-width: 768px) and (max-width: 811px)" srcset="docs/assets/readme/hero/banner-compact-v3.svg"><source
    media="(max-width: 1119px)" srcset="docs/assets/readme/hero/banner-medium-v3.svg"><img
    src="docs/assets/readme/hero/banner-v3.svg" width="100%" align="top"
    alt="nanolize — Code with Agents. Code2Video turns a written brief into a film, from apollo_11.md to apollo_11.mp4. Start nano with nano-skill, or use nanolize to simplify an existing repository."></picture><a href="https://nvlabs.github.io/nanolize/"><picture><source
    media="(max-width: 515px), (min-width: 768px) and (max-width: 811px)" srcset="docs/assets/readme/hero/nav/project-small.svg" width="26.041%"><source
    media="(max-width: 1119px)" srcset="docs/assets/readme/hero/nav/project-medium.svg" width="29.814%"><img
    src="docs/assets/readme/hero/nav/project.svg" width="18.645%" align="top" alt="Project page"></picture></a><a href="https://nvlabs.github.io/nanolize/doc"><picture><source
    media="(max-width: 515px), (min-width: 768px) and (max-width: 811px)" srcset="docs/assets/readme/hero/nav/docs-small.svg" width="18.541%"><source
    media="(max-width: 1119px)" srcset="docs/assets/readme/hero/nav/docs-medium.svg" width="16.944%"><img
    src="docs/assets/readme/hero/nav/docs.svg" width="9.27%" align="top" alt="Documentation"></picture></a><a href="#quick-start"><picture><source
    media="(max-width: 515px), (min-width: 768px) and (max-width: 811px)" srcset="docs/assets/readme/hero/nav/start-small.svg" width="30.104%"><source
    media="(max-width: 1119px)" srcset="docs/assets/readme/hero/nav/start-medium.svg" width="24.537%"><img
    src="docs/assets/readme/hero/nav/start.svg" width="13.854%" align="top" alt="Quick start"></picture></a><a href="https://arxiv.org/abs/2612.10354"><picture><source
    media="(max-width: 515px), (min-width: 768px) and (max-width: 811px)" srcset="docs/assets/readme/hero/nav/report-small.svg" width="25.312%"><source
    media="(max-width: 1119px)" srcset="docs/assets/readme/hero/nav/report-medium.svg" width="28.703%"><img
    src="docs/assets/readme/hero/nav/report.svg" width="14.374%" align="top" alt="Technical report"></picture></a><a href="https://youtu.be/xcmsp6PqqwI"><picture><source
    media="(max-width: 515px), (min-width: 768px) and (max-width: 811px)" srcset="docs/assets/readme/hero/nav/video-small.svg" width="25.52%"><source
    media="(max-width: 1119px)" srcset="docs/assets/readme/hero/nav/video-medium.svg" width="28.611%"><img
    src="docs/assets/readme/hero/nav/video.svg" width="9.843%" align="top" alt="Watch the overview video on YouTube"></picture></a><a href="https://www.youtube.com/watch?v=M8on5zC0rvE"><picture><source
    media="(max-width: 515px), (min-width: 768px) and (max-width: 811px)" srcset="docs/assets/readme/hero/nav/tutorial-small.svg" width="25.729%"><source
    media="(max-width: 1119px)" srcset="docs/assets/readme/hero/nav/tutorial-medium.svg" width="27.592%"><img
    src="docs/assets/readme/hero/nav/tutorial.svg" width="11.25%" align="top" alt="Watch the tutorial on YouTube"></picture></a><a href="#-nano-code2video"><picture><source
    media="(max-width: 515px), (min-width: 768px) and (max-width: 811px)" srcset="docs/assets/readme/hero/nav/films-small.svg" width="48.75%"><source
    media="(max-width: 1119px)" srcset="docs/assets/readme/hero/nav/films-medium.svg" width="43.796%"><img
    src="docs/assets/readme/hero/nav/films.svg" width="22.76%" align="top" alt="Nano Code2Video films and source code"></picture></a><picture><source
    media="(max-width: 515px), (min-width: 768px) and (max-width: 811px)" srcset="docs/assets/readme/repository-tree-compact.svg"><source
    media="(max-width: 1119px)" srcset="docs/assets/readme/repository-tree-medium.svg"><img
    src="docs/assets/readme/repository-tree.svg" width="100%" align="top" alt="Repository tree. In nano-code2video/, harness/ coordinates agents, renders Blender scenes on a GPU cluster and checks the resulting film. skill/ contains rendering guides and capture tools. nanolize/ contains the Python core engine, CLI, MCP server and plugin workflows. nano-skill/SKILL.md contains the general coding rules."></picture>
</p>

## 🎬 Nano Code2Video<a name="nano-code2video"></a>

- [Nano Code2Video skill](nano-code2video/skill/) helps a single agent write code to build 3D scenes, animate cameras and sync sound.
- [nano code2video harness](nano-code2video/harness/) coordinates multiple agents to build Blender scenes, compare shots and render the film on a Slurm cluster.

<table>
  <thead>
    <tr>
      <th scope="col" align="left" width="245">Film</th>
      <th scope="col" align="left" width="85">Video</th>
      <th scope="col" align="left" width="85">Code</th>
      <th scope="col" align="left">Length</th>
      <th scope="col" align="left">Agents</th>
      <th scope="col" align="left">Tokens<br>(M)</th>
      <th scope="col" align="left">Model<br>cost (API)</th>
      <th scope="col" align="left">GPU<br>hours</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row" align="left">Apollo 11 Extended</th>
      <td align="left"><a href="https://x.com/yukangchen_/status/2136895197141401695">X</a></td>
      <td align="left"><a href="https://github.com/NVlabs/nanolize/tree/code2video-apollo-11">Code</a></td>
      <td align="left">422s</td>
      <td align="left">14,458</td>
      <td align="left">25,501</td>
      <td align="left">$15,585.39</td>
      <td align="left">715.43</td>
    </tr>
    <tr>
      <th scope="row" align="left">Apollo 11 (<a href="https://nanolize.github.io/nano-apollo-11/">Blog</a>)</th>
      <td align="left"><a href="https://x.com/yukangchen_/status/2135771460216168536">X</a></td>
      <td align="left"><a href="https://github.com/NVlabs/nanolize/tree/code2video-apollo-11">Code</a></td>
      <td align="left">232s</td>
      <td align="left">14,271</td>
      <td align="left">23,381</td>
      <td align="left">$14,660.39</td>
      <td align="left">500.43</td>
    </tr>
    <tr>
      <th scope="row" align="left">Concorde Chases the Sun (<a href="https://nanolize.github.io/concorde/">Blog</a>)</th>
      <td align="left"><a href="https://x.com/yukangchen_/status/2137960652350337153">X</a></td>
      <td align="left"><a href="https://github.com/NVlabs/nanolize/tree/code2video-concorde">Code</a></td>
      <td align="left">199s</td>
      <td align="left">9,799</td>
      <td align="left">18,566</td>
      <td align="left">$12,890.68</td>
      <td align="left">494.32</td>
    </tr>
    <tr>
      <th scope="row" align="left">The Rooftop Pear Tree</th>
      <td align="left"><a href="https://x.com/yukangchen_/status/2137594486599700972">X</a></td>
      <td align="left"><a href="https://github.com/NVlabs/nanolize/tree/code2video-pear-tree">Code</a></td>
      <td align="left">30s</td>
      <td align="left">4,681</td>
      <td align="left">13,913</td>
      <td align="left">$8,534.10</td>
      <td align="left">590.60</td>
    </tr>
    <tr>
      <th scope="row" align="left">Robot Badminton</th>
      <td align="left"><a href="https://x.com/yukangchen_/status/2137594486599700972">X</a></td>
      <td align="left"><a href="https://github.com/NVlabs/nanolize/tree/code2video-robot-badminton">Code</a></td>
      <td align="left">30s</td>
      <td align="left">3,261</td>
      <td align="left">8,176</td>
      <td align="left">$5,169.18</td>
      <td align="left">588.38</td>
    </tr>
    <tr>
      <th scope="row" align="left">Rally in the Rain (<a href="https://nanolize.github.io/nanolize-rally/">Blog</a>)</th>
      <td align="left"><a href="https://x.com/yukangchen_/status/2136144236978610311">X</a></td>
      <td align="left"><a href="https://github.com/NVlabs/nanolize/tree/code2video-rally">Code</a></td>
      <td align="left">40s</td>
      <td align="left">515</td>
      <td align="left">6,281</td>
      <td align="left">$4,518.60</td>
      <td align="left">731.30</td>
    </tr>
    <tr>
      <th scope="row" align="left">Flight over the Pyramids</th>
      <td align="left"><a href="https://x.com/yukangchen_/status/2137594486599700972">X</a></td>
      <td align="left"><a href="https://github.com/NVlabs/nanolize/tree/code2video-pyramids">Code</a></td>
      <td align="left">29s</td>
      <td align="left">821</td>
      <td align="left">3,214</td>
      <td align="left">$2,013.30</td>
      <td align="left">379.53</td>
    </tr>
    <tr>
      <th scope="row" align="left">Space Elevator</th>
      <td align="left"><a href="https://x.com/yukangchen_/status/2135684721850163548">X</a></td>
      <td align="left"><a href="https://github.com/NVlabs/nanolize/tree/code2video-space-elevator">Code</a></td>
      <td align="left">28s</td>
      <td align="left">1,103</td>
      <td align="left">1,833</td>
      <td align="left">$1,211.43</td>
      <td align="left">39.44</td>
    </tr>
    <tr>
      <th scope="row" align="left">Nano Interstellar (<a href="https://nanolize.github.io/nano-interstellar/">Blog</a>)</th>
      <td align="left"><a href="https://x.com/yukangchen_/status/2135557197644095621">X</a></td>
      <td align="left"><a href="https://github.com/NVlabs/nanolize/tree/code2video-black-hole">Code</a></td>
      <td align="left">30s</td>
      <td align="left">761</td>
      <td align="left">1,039</td>
      <td align="left">$703.72</td>
      <td align="left">25.40</td>
    </tr>
    <tr>
      <th scope="row" align="left">The Last Bowl</th>
      <td align="left"><a href="https://x.com/yukangchen_/status/2135234778836381697">X</a></td>
      <td align="left"><a href="https://github.com/NVlabs/nanolize/tree/code2video-last-bowl">Code</a></td>
      <td align="left">30s</td>
      <td align="left">364</td>
      <td align="left">1,088</td>
      <td align="left">$691.30</td>
      <td align="left">41.18</td>
    </tr>
    <tr>
      <th scope="row" align="left">Relay Station</th>
      <td align="left"><a href="https://x.com/yukangchen_/status/2135055694537884013">X</a></td>
      <td align="left"><a href="https://github.com/NVlabs/nanolize/tree/code2video-relay-station">Code</a></td>
      <td align="left">15s</td>
      <td align="left">172</td>
      <td align="left">598</td>
      <td align="left">$376.60</td>
      <td align="left">22.81</td>
    </tr>
    <tr>
      <th scope="row" align="left">The&nbsp;Watchmaker</th>
      <td align="left"><a href="https://x.com/yukangchen_/status/2135405053049725358">X</a></td>
      <td align="left"><a href="https://github.com/NVlabs/nanolize/tree/code2video-watchmaker">Code</a></td>
      <td align="left">15s</td>
      <td align="left">181</td>
      <td align="left">548</td>
      <td align="left">$358.44</td>
      <td align="left">25.08</td>
    </tr>
  </tbody>
</table>

The figures cover each production as a whole, including supporting sessions. A production may span multiple runs and manual edits. **Agents** counts sessions with recorded usage. **Model cost** is an estimate at historical rates and excludes GPU charges. **GPU hours** count allocated capacity, including time between renders. The published edits can require external assets and human input beyond a single run.

## 💡 Start nano. Stay nano.

- [***nano-skill***](nano-skill/) helps agents write lean code from the first pass with the general-purpose [nano-coding](nano-skill/SKILL.md) skill.
- [***nanolize***](nanolize/) simplifies an existing repository and verifies the behaviors you choose to preserve.

## Quick Start

### Option 1 (Nano Code2Video harness) — Make a film from a brief

The [Nano Code2Video harness](nano-code2video/harness/) coordinates agents on a Linux Slurm cluster to build, review and render Blender scenes. In [The Marble](nano-code2video/harness/examples/minimal/brief.md), a glass marble rolls across a desk and stops against a book in one four-second shot.

The full example requires **one node with four CUDA GPUs** and paid model sessions. You can test the pipeline first on CPU without spending model credits.

<details>
<summary>First-time setup on a Slurm cluster</summary>

Check the [requirements](nano-code2video/harness/docs/QUICKSTART.md#1-what-you-need), including Blender 4.5 LTS, FFmpeg and bubblewrap. On the login node, start at the root of a full nanolize checkout. Set `ROOT` to a new directory on shared storage. The harness takes a snapshot of the entire checkout, so give it a standalone copy.

```bash
ROOT=/path/to/shared/workspace
mkdir -p "$ROOT/exp" "$ROOT/assets"
git subtree split --prefix=nano-code2video/harness -b c2v-standalone
git clone --no-local --single-branch --branch c2v-standalone . "$ROOT/exp/c2v"
cd "$ROOT/exp/c2v"
cp site/site.example.json site.json
```

Fill in the [site settings](nano-code2video/harness/docs/SITE.md) in `site.json`. Keep it private and check which shared paths agents can read.

Validate the file and submit a [CPU smoke test](nano-code2video/harness/examples/smoke/README.md). It uses stand-in agents and needs no model logins, but it still uses cluster CPU time and requires the Codex CLI directory specified by `tools.codex_package`.

```bash
python3 siteconf.py && examples/smoke/start.sh
```

Wait for `SMOKE PASS` in the log. Open the printed video path to check the two-second test clip.

</details>

Sign in to Codex CLI and Claude Code. From the configured standalone checkout, prepare the [marble scene](nano-code2video/harness/examples/minimal/README.md) with a new pool name such as `first`.

```bash
examples/minimal/start.sh first
```

Review the usage estimate. **Running the printed `supply` command requests the four-GPU node and starts paid model sessions.** [Monitor the run](nano-code2video/harness/docs/QUICKSTART.md#7-watch-a-run-hold-it-stop-it) and find the 960 × 540 video in `$ROOT/exp/c2vruns/first/marble/film/`.

### Option 2 (standalone skills): Start nano - Write nano code from the start

Choose [**nano-coding**](nano-skill/SKILL.md) for general software, [**nano-code2video**](nano-code2video/skill/SKILL.md) for procedural video, or both. From the repository root, copy each skill you want into your agent’s `skills/` directory. Neither requires a daemon.

```bash
mkdir -p ~/.claude/skills/nano-coding
cp nano-skill/SKILL.md ~/.claude/skills/nano-coding/

mkdir -p ~/.claude/skills/nano-code2video
cp -R nano-code2video/skill/. ~/.claude/skills/nano-code2video/
```

<details>
<summary>Paths for <b>Codex</b>, <b>Gemini / Antigravity</b>, and <b>Cursor</b></summary>

Replace `~/.claude/skills` above with your harness's skill directory (keep `references/` & `assets/` inside `nano-code2video/`):

- **Codex**: `~/.codex/skills/`
- **Gemini / Antigravity**: `~/.gemini/antigravity/skills/` (or `~/.gemini/skills/`)
- **Cursor**: `~/.cursor/skills/`

</details>

### Option 3 (*nanolize*): Stay nano - Rewrite any repo into a nano one

You need **Python 3.11+ and Git**. On Linux, Claude Code and Antigravity runners use bubblewrap (`bwrap`) by default. All `product=video` renders require it.

Install the CLI and plugin once, then use `nanolize doctor` to check the prerequisites you specify for your repository.

```bash
uv tool install --python 3.12 git+https://github.com/NVlabs/nanolize.git
claude plugin marketplace add https://github.com/NVlabs/nanolize.git && claude plugin install nanolize@nanolize
nanolize doctor path/to/repo
```

Point your agent at a clean Git checkout. The rewrite runs in an isolated worktree and leaves your checkout and branch unchanged. By default, run state lives in `nanolize-runs/<repository>/` beside your checkout.

```text
/nanolize:nanolize path/to/repo                              # interactive capability selector
/nanolize:nanolize path/to/repo scope=all unattended=on      # full-repo unattended rewrite
/nanolize:nanolize path/to/repo product=video                # Code2Video repo: verify rendered video & audio
```

<details>
<summary>More options (<code>product=video</code> flags, <b>Codex</b>, <b>Gemini / Antigravity</b>, MCP, or without <code>uv</code>)</summary>

#### Video / Code2Video repositories (`product=video`)

Product mode starts without capability selection or a Submit step. It traces the build and render to identify the files they use. If tracing is unavailable, it starts with all Git-tracked files. It simplifies the code in an isolated worktree and checks the resulting video and audio against the original. See [Product mode](docs/product-mode.md).

```text
# Defaults: accept=visual (visual match + bit-identical audio), sizes=one (single delivery size)
/nanolize:nanolize path/to/repo product=video
/nanolize:nanolize path/to/repo product=video render="bash render.sh"
/nanolize:nanolize path/to/repo product=video accept=exact sizes=all
```

- **Works with**: `agent=`, `model=`, `effort=`, `parallel=`, Slurm flags (`gpu_partition=`, `gpu_qos=`), `--cn`
- **Not combined with**: `scope=`, `carry=`, `untested=`, `performance=on`, `pair=on`

#### Other harnesses & install methods

```bash
# Codex plugin — invoke with: $nanolize path/to/repo [product=video]
codex plugin marketplace add https://github.com/NVlabs/nanolize.git
codex plugin add nanolize@nanolize

# Gemini / Antigravity CLI — invoke with: /nanolize path/to/repo [product=video]
agy plugin install https://github.com/NVlabs/nanolize.git

# Any other MCP client
nanolize serve

# Without uv (pipx)
pipx install git+https://github.com/NVlabs/nanolize.git

# Without uv (standard venv)
python3 -m venv ~/.local/share/nanolize/venv
~/.local/share/nanolize/venv/bin/pip install git+https://github.com/NVlabs/nanolize.git
mkdir -p ~/.local/bin && ln -sf ~/.local/share/nanolize/venv/bin/nanolize ~/.local/bin/nanolize
```

</details>

> To stop a single job, use [**Cancel run**](docs/reliable-workflows.md#cancel-and-resume-the-existing-job) on its run page. **`nanolize stop` can also cancel your other active jobs on this machine.** Preview the affected processes with `nanolize stop --dry-run` first.

## Examples

- **Nano Code2Video harness** — The [brief for *Street Corner After Rain*](nano-code2video/harness/scenes/corner.md) calls for three five-second shots in 4K. Start with a wide view of the wet street, move in on a food stall, then cut to a close-up. To try your own scene, copy the [production config](nano-code2video/harness/examples/production/production.json) and set `scene` to the path of your brief. This example sets a limit of 80 GPUs in [`supply.opts`](nano-code2video/harness/examples/production/supply.opts). [Review the GPU limit](nano-code2video/harness/docs/QUICKSTART.md#5-production-settings) before launching.
- **General repositories**: 23 repositories rewritten by *nanolize* across Python, C++, C, Rust, Go, JavaScript, and TypeScript, averaging **45.3% fewer tokens** across 9 full-repo Python benchmarks and **58.8% fewer source tokens** across 14 multi-language repos, with **1,318/1,318** frozen behavior checks passing. Browse the repos under [`github.com/nanolize`](https://github.com/nanolize) and side-by-side demos on the [project page](https://nvlabs.github.io/nanolize/#repos).
- **Code2Video**: Across 23 side-by-side procedural video comparisons (without vs. with *nano-code2video*), runs average **51.4% smaller code**, **68.7% fewer session tokens**, and **53.2% lower cost**. Browse the source code under [`nanolize/code2video-nano`](https://github.com/nanolize/code2video-nano) and side-by-side videos on the [Code2Video page](https://nanolize.github.io/nanolize-code2video-page/).

## Documentation

| Guide | Description |
|---|---|
| [Docs Home](https://nvlabs.github.io/nanolize/doc) | Full documentation, concepts, verification model, FAQ, and other agents (e.g. `pi`) |
| [Options & CLI](https://nvlabs.github.io/nanolize/doc/reference/options/) | Run flags (`scope`, `parallel`, `pair`, `carry`, `untested`, `performance`) and CLI reference |
| [Guides](https://nvlabs.github.io/nanolize/doc/guides/run-page/) | Live run page, unattended runs, keeping code unchanged, and Slurm clusters |
| [Frontend Page Example](https://nanolize.github.io/nanolize-frontend-page/tmp-project-page/) | Use the replay as a dry run to explore the capability tree, timeline, and verification results |
| [nano code2video harness](nano-code2video/harness/docs/QUICKSTART.md) | Configure a cluster, run a smoke test and estimate the cost of a first scene |
| [Product Mode (Code2Video)](docs/product-mode.md) | Video-verified rewrites (`product=video`), visual/exact acceptance, and trace-based need sets |

## How to contribute

Pull requests are welcome. The JavaScript tests require Node.js. To match [CI](.github/workflows/ci.yml) on Linux, install FFmpeg and `strace` so the video rendering and tracing tests run. Activate a Python virtual environment, then run these commands from the repository root before pushing.

```bash
python -m pip install -e . pytest pytest-xdist
python -m unittest discover -s tests -v
node --test tests/*.test.cjs tests/*.test.mjs
```

## License

*nanolize* and the [nano code2video harness](nano-code2video/harness/) are licensed under the [Apache License 2.0](LICENSE). The harness includes its own [license file](nano-code2video/harness/LICENSE) for standalone checkouts. Bundled third-party assets retain the terms listed in [NOTICE](nano-code2video/harness/NOTICE).

## Acknowledgement
- [REA](https://github.com/morluto/rea): the plugin structure takes inspiration from REA.
- [codegraph](https://github.com/colbymchenry/codegraph): the structure index of a repository is built by codegraph.
