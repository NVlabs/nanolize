<p align="center">
  <picture>
    <source media="(max-width: 620px), (min-width: 768px) and (max-width: 960px)" srcset="docs/assets/readme/hero/masthead-compact.svg">
    <img src="docs/assets/readme/hero/masthead.svg" width="100%" alt="nanolize — Write leaner code with AI agents">
  </picture>
</p>

<p align="center">
  <b>
    <a href="https://nvlabs.github.io/nanolize/" title="Project page">Project</a> ·
    <a href="https://nvlabs.github.io/nanolize/doc" title="Documentation">Docs</a> ·
    <a href="https://youtu.be/xcmsp6PqqwI" title="Watch the nanolize video on YouTube">Video</a> ·
    <a href="https://www.youtube.com/watch?v=M8on5zC0rvE" title="Watch the nanolize tutorial on YouTube">Tutorial</a>
  </b><br>
  <a href="#quick-start">Quick&nbsp;Start</a> ·
  <a href="#nano-code2video" title="nano Code2Video">Code2Video</a> ·
  <a href="https://arxiv.org/abs/2612.10354" title="Technical report on arXiv">Paper</a>
</p>

## Start nano. Stay nano.

- **New project** · Use [nano-skill](nano-skill/) to keep code lean from the first commit.
- **Existing repository** · Use [nanolize](src/nanolize/) to simplify code and verify key behaviors.

<p align="center">
  <picture>
    <source media="(max-width: 620px), (min-width: 768px) and (max-width: 960px)" srcset="docs/assets/readme/repository-tree-compact.svg">
    <img src="docs/assets/readme/repository-tree.svg" width="100%" alt="Repository tree. nano-skill/ contains nano-coding/ and nano-code2video/. The nanolize/ Python package contains cli.py, mcp_server.py, and runners/.">
  </picture>
</p>

## nano Code2Video

Choose a film to watch on Google Drive or explore the code that rendered it.

<table>
  <thead>
    <tr><th align="left" width="480">Watch in 4K</th><th align="left" width="480">Resources</th></tr>
  </thead>
  <tbody>
    <tr>
      <td><a href="https://drive.google.com/file/d/1DW38ApL0PU69dqm99T4OlquTJqxGo_gs/view?usp=drivesdk" title="Watch Apollo 11 in 4K on Google Drive">Apollo 11</a></td>
      <td>
        <a href="https://github.com/NVlabs/nanolize/tree/code2video-apollo-11" title="Apollo 11 source code">Code</a> ·
        <a href="https://x.com/yukangchen_/status/2135771460216168536" title="Apollo 11 on X">X</a> ·
        <a href="https://nanolize.github.io/nano-apollo-11/" title="Read about Apollo 11">Blog</a>
      </td>
    </tr>
    <tr>
      <td><a href="https://drive.google.com/file/d/1VyM_M5OALiigZHlCvnAtmBKsrOHSyH7M/view?usp=drivesdk" title="Watch Space Elevator in 4K on Google Drive">Space Elevator</a></td>
      <td>
        <a href="https://github.com/NVlabs/nanolize/tree/code2video-space-elevator" title="Space Elevator source code">Code</a> ·
        <a href="https://x.com/yukangchen_/status/2135684721850163548" title="Space Elevator on X">X</a>
      </td>
    </tr>
    <tr>
      <td><a href="https://drive.google.com/file/d/1Fiuieru_s2ZGkBZeAoKruAmN6ClKtlOy/view?usp=drivesdk" title="Watch Nano Interstellar in 4K on Google Drive">Nano Interstellar</a></td>
      <td>
        <a href="https://github.com/NVlabs/nanolize/tree/code2video-black-hole" title="Nano Interstellar source code">Code</a> ·
        <a href="https://x.com/yukangchen_/status/2135557197644095621" title="Nano Interstellar on X">X</a> ·
        <a href="https://nanolize.github.io/nano-interstellar/" title="Read about Nano Interstellar">Blog</a>
      </td>
    </tr>
    <tr>
      <td><a href="https://drive.google.com/file/d/1KzHmXiTbbhg-rTtgQUoTNKeg_1saBWh_/view?usp=drivesdk" title="Watch The Watchmaker in 4K on Google Drive">The Watchmaker</a></td>
      <td>
        <a href="https://github.com/NVlabs/nanolize/tree/code2video-watchmaker" title="The Watchmaker source code">Code</a> ·
        <a href="https://x.com/yukangchen_/status/2135405053049725358" title="The Watchmaker on X">X</a>
      </td>
    </tr>
    <tr>
      <td><a href="https://drive.google.com/file/d/1GaIF0oBFZfzgeVXixqf-ZvgqdcKxVb05/view?usp=drivesdk" title="Watch The Last Bowl in 4K on Google Drive">The Last Bowl</a></td>
      <td>
        <a href="https://github.com/NVlabs/nanolize/tree/code2video-last-bowl" title="The Last Bowl source code">Code</a> ·
        <a href="https://x.com/yukangchen_/status/2135234778836381697" title="The Last Bowl on X">X</a>
      </td>
    </tr>
    <tr>
      <td><a href="https://drive.google.com/file/d/1kIx7Hi4EYEJduqyxwv7TiDxwuEiu7HHE/view?usp=drivesdk" title="Watch Relay Station in 4K on Google Drive">Relay Station</a></td>
      <td>
        <a href="https://github.com/NVlabs/nanolize/tree/code2video-relay-station" title="Relay Station source code">Code</a> ·
        <a href="https://x.com/yukangchen_/status/2135055694537884013" title="Relay Station on X">X</a>
      </td>
    </tr>
  </tbody>
</table>

## Quick Start

### Start nano with standalone skills

Use `nano-coding` for software and `nano-code2video` for procedural video, 3D and shaders. Both load references on demand and require no background service.

Run this once to install both [skills](nano-skill/) in Claude Code.

```bash
git clone --depth 1 https://github.com/NVlabs/nanolize.git /tmp/nanolize-skills && \
  mkdir -p ~/.claude/skills && \
  cp -R /tmp/nanolize-skills/nano-skill/nano-* ~/.claude/skills/ && \
  rm -rf /tmp/nanolize-skills
```

<details>
<summary>Paths for <b>Codex</b>, <b>Gemini / Antigravity</b>, and <b>Cursor</b></summary>

Use the path for your agent in place of `~/.claude/skills`. Keep `references/` and `assets/` inside `nano-code2video/`.

- **Codex** · `~/.codex/skills/`
- **Gemini / Antigravity** · `~/.gemini/antigravity/skills/` (or `~/.gemini/skills/`)
- **Cursor** · `~/.cursor/skills/`

</details>

### Stay nano with the plugin

Install the CLI and Claude Code plugin once.

```bash
uv tool install --python 3.12 git+https://github.com/NVlabs/nanolize.git
claude plugin marketplace add https://github.com/NVlabs/nanolize.git && \
  claude plugin install nanolize@nanolize
```

In Claude Code, choose how to run nanolize on a clean Git checkout.

```text
# Choose which capabilities to preserve
/nanolize:nanolize path/to/repo

# Rewrite the full repository unattended
/nanolize:nanolize path/to/repo scope=all unattended=on

# Verify rendered video and audio
/nanolize:nanolize path/to/repo product=video
```

<details>
<summary>Video options, other agents, MCP and installation without <code>uv</code></summary>

#### Video / Code2Video repositories (`product=video`)

In video mode, nanolize traces the files the renderer reads and simplifies the code in a separate workspace. It checks the rendered video and audio against the original. You can skip capability selection and the Submit step. See [Product mode](docs/product-mode.md).

```text
# Defaults: accept=visual (visual match + bit-identical audio), sizes=one (single delivery size)
/nanolize:nanolize path/to/repo product=video
/nanolize:nanolize path/to/repo product=video render="bash render.sh"
/nanolize:nanolize path/to/repo product=video accept=exact sizes=all
```

- **Compatible options** · `agent=`, `model=`, `effort=`, `parallel=`, Slurm flags (`gpu_partition=`, `gpu_qos=`), `--cn`
- **Incompatible options** · `scope=`, `carry=`, `untested=`, `performance=on`, `pair=on`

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

> **Requirements** · Install Python 3.11+ and Git. On Linux, Claude Code, Gemini and `product=video` renders also require `bwrap` (bubblewrap).
>
> Work stays in `nanolize-runs/<repository>/`, leaving your checkout and branch untouched. Run `nanolize stop` to shut down background processes.

</details>

## Examples

### Repository rewrites

nanolize rewrote 23 repositories across Python, C++, C, Rust, Go, JavaScript and TypeScript. The rewrites passed **1,318 of 1,318** frozen behavior checks.

- **45.3% fewer tokens** on average across 9 full-repository Python benchmarks.
- **58.8% fewer source tokens** on average across 14 repositories in the multilingual benchmark.

[Browse the repositories](https://github.com/nanolize) · [Compare before and after](https://nvlabs.github.io/nanolize/#repos)

### Code2Video

Across 23 side-by-side video comparisons, runs with *nano-skill* averaged **51.4% smaller code**, **68.7% fewer session tokens** and **53.2% lower cost** than runs without it.

[Browse the source](https://github.com/nanolize/code2video-nano) · [Compare the videos](https://nanolize.github.io/nanolize-code2video-page/)

## Documentation

- [Docs home](https://nvlabs.github.io/nanolize/doc) · Concepts, verification, supported agents and FAQ
- [Options and CLI](https://nvlabs.github.io/nanolize/doc/reference/options/) · Commands and run flags
- [Guides](https://nvlabs.github.io/nanolize/doc/guides/run-page/) · Live progress, unattended runs, preserving code and Slurm
- [Product mode](docs/product-mode.md) · How nanolize checks video and audio
- [中文手册](docs/manual.zh-CN.md) · Chinese user manual

## Community

[Join us on Discord](https://discord.gg/dfVuTAB4GD) or scan the QR code on the right for WeChat.

<p align="center">
  <img src="docs/assets/readme/hero/bottom.png" width="100%" alt="Join the nanolize community. Scan the left QR code for Discord or the right one for WeChat.">
</p>

## How to contribute

Pull requests are welcome. Run both test suites before pushing.

```bash
python -m unittest discover -s tests -v
node --test tests/*.test.cjs tests/*.test.mjs
```

## License

nanolize is available under the [Apache 2.0 license](LICENSE).

## Acknowledgement

[REA](https://github.com/morluto/rea) inspired the plugin structure. [codegraph](https://github.com/colbymchenry/codegraph) builds the repository structure index.
