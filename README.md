<p align="center">
  <picture><img src="docs/assets/readme/hero/top.gif" width="100%" alt="nanolize — Code with Agents. Start nano with nano-skill, or use nanolize to simplify an existing repository."></picture>
</p>

<p align="center">
  <strong><a href="https://nvlabs.github.io/nanolize/">Project&nbsp;Page</a></strong> ·
  <strong><a href="https://nvlabs.github.io/nanolize/doc" title="Documentation">Docs</a></strong> ·
  <a href="https://youtu.be/xcmsp6PqqwI" title="Watch the nanolize video on YouTube">🎬&nbsp;Video</a> ·
  <a href="https://www.youtube.com/watch?v=M8on5zC0rvE" title="Watch the nanolize tutorial on YouTube">🎓&nbsp;Tutorial</a>
  <br>
  <sub>
    <a href="#quick-start">Quick Start</a> &nbsp;·&nbsp;
    <a href="#nano-code2video">nano Code2Video</a> &nbsp;·&nbsp;
    <a href="https://arxiv.org/abs/2612.10354">Tech Report</a>
  </sub>
</p>

## 💡 Start nano. Stay nano.

- [***nano-skill***](nano-skill/) helps agents write lean code from the first pass, for both general software and Code2Video.
- [***nanolize***](src/nanolize/) simplifies an existing repository and verifies the behaviors you choose to preserve.

<p align="center">
  <picture>
    <source media="(max-width: 620px), (min-width: 768px) and (max-width: 960px)" srcset="docs/assets/readme/repository-tree-compact.svg">
    <img src="docs/assets/readme/repository-tree.svg" width="100%" alt="Repository tree. nano-skill/ contains nano-coding/ and nano-code2video/. nanolize/ contains cli.py, mcp_server.py, and runners/.">
  </picture>
</p>

## nano Code2Video

<table>
  <thead>
    <tr>
      <th scope="col" align="left" width="420">Code2Video films</th>
      <th scope="col" align="center" width="320">Google Drive</th>
      <th scope="col" align="center" width="222">X (Twitter)</th>
      <th scope="col" align="center" width="157">Source</th>
      <th scope="col" align="center" width="131">Blog</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <th scope="row" align="left">Apollo 11</th>
      <td align="center"><a href="https://drive.google.com/file/d/1DW38ApL0PU69dqm99T4OlquTJqxGo_gs/view?usp=drivesdk">4K</a></td>
      <td align="center"><a href="https://x.com/yukangchen_/status/2135771460216168536">Post</a></td>
      <td align="center"><a href="https://github.com/NVlabs/nanolize/tree/code2video-apollo-11">Code</a></td>
      <td align="center"><a href="https://nanolize.github.io/nano-apollo-11/">Read</a></td>
    </tr>
    <tr>
      <th scope="row" align="left">Space Elevator</th>
      <td align="center"><a href="https://drive.google.com/file/d/1VyM_M5OALiigZHlCvnAtmBKsrOHSyH7M/view?usp=drivesdk">4K</a></td>
      <td align="center"><a href="https://x.com/yukangchen_/status/2135684721850163548">Post</a></td>
      <td align="center"><a href="https://github.com/NVlabs/nanolize/tree/code2video-space-elevator">Code</a></td>
      <td align="center">—</td>
    </tr>
    <tr>
      <th scope="row" align="left">Nano Interstellar</th>
      <td align="center"><a href="https://drive.google.com/file/d/1Fiuieru_s2ZGkBZeAoKruAmN6ClKtlOy/view?usp=drivesdk">4K</a></td>
      <td align="center"><a href="https://x.com/yukangchen_/status/2135557197644095621">Post</a></td>
      <td align="center"><a href="https://github.com/NVlabs/nanolize/tree/code2video-black-hole">Code</a></td>
      <td align="center"><a href="https://nanolize.github.io/nano-interstellar/">Read</a></td>
    </tr>
    <tr>
      <th scope="row" align="left">The Watchmaker</th>
      <td align="center"><a href="https://drive.google.com/file/d/1KzHmXiTbbhg-rTtgQUoTNKeg_1saBWh_/view?usp=drivesdk">4K</a></td>
      <td align="center"><a href="https://x.com/yukangchen_/status/2135405053049725358">Post</a></td>
      <td align="center"><a href="https://github.com/NVlabs/nanolize/tree/code2video-watchmaker">Code</a></td>
      <td align="center">—</td>
    </tr>
    <tr>
      <th scope="row" align="left">The Last Bowl</th>
      <td align="center"><a href="https://drive.google.com/file/d/1GaIF0oBFZfzgeVXixqf-ZvgqdcKxVb05/view?usp=drivesdk">4K</a></td>
      <td align="center"><a href="https://x.com/yukangchen_/status/2135234778836381697">Post</a></td>
      <td align="center"><a href="https://github.com/NVlabs/nanolize/tree/code2video-last-bowl">Code</a></td>
      <td align="center">—</td>
    </tr>
    <tr>
      <th scope="row" align="left">Relay Station</th>
      <td align="center"><a href="https://drive.google.com/file/d/1kIx7Hi4EYEJduqyxwv7TiDxwuEiu7HHE/view?usp=drivesdk">4K</a></td>
      <td align="center"><a href="https://x.com/yukangchen_/status/2135055694537884013">Post</a></td>
      <td align="center"><a href="https://github.com/NVlabs/nanolize/tree/code2video-relay-station">Code</a></td>
      <td align="center">—</td>
    </tr>
  </tbody>
</table>

## Quick Start

### Option 1 (*nano-skill*): Start nano - Write nano code from the start

Copy the zero-daemon skill folders from [`nano-skill/`](nano-skill/)—**`nano-coding`** (general software) and **`nano-code2video`** (procedural video, 3D & shaders)—once into your agent's `skills/` directory; both skills and each stack's `references/` load on demand via progressive disclosure:

```bash
git clone --depth 1 https://github.com/NVlabs/nanolize.git /tmp/nanolize-skills && \
  mkdir -p ~/.claude/skills && \
  cp -R /tmp/nanolize-skills/nano-skill/nano-* ~/.claude/skills/ && \
  rm -rf /tmp/nanolize-skills
```

<details>
<summary>Paths for <b>Codex</b>, <b>Gemini / Antigravity</b>, and <b>Cursor</b></summary>

Replace `~/.claude/skills` above with your harness's skill directory (keep `references/` & `assets/` inside `nano-code2video/`):

- **Codex**: `~/.codex/skills/`
- **Gemini / Antigravity**: `~/.gemini/antigravity/skills/` (or `~/.gemini/skills/`)
- **Cursor**: `~/.cursor/skills/`

</details>

### Option 2 (*nanolize*): Stay nano - Rewrite any repo into a nano one

Install the CLI and plugin once, then point your agent at any clean Git checkout:

```bash
uv tool install --python 3.12 git+https://github.com/NVlabs/nanolize.git
claude plugin marketplace add https://github.com/NVlabs/nanolize.git && claude plugin install nanolize@nanolize
```

```text
/nanolize:nanolize path/to/repo                              # interactive capability selector
/nanolize:nanolize path/to/repo scope=all unattended=on      # full-repo unattended rewrite
/nanolize:nanolize path/to/repo product=video                # Code2Video repo: verify rendered video & audio
```

<details>
<summary>More options (<code>product=video</code> flags, <b>Codex</b>, <b>Gemini / Antigravity</b>, MCP, or without <code>uv</code>)</summary>

#### Video / Code2Video repositories (`product=video`)

Traces only the files the render reads, verifies the rendered video and audio against the original, and shrinks the code in place with no capability selection or Submit step. See [Product mode](docs/product-mode.md).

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

> **Requirements:** Python 3.11+, Git, and `bwrap` (bubblewrap) on Linux (required for Claude Code / Gemini runners and `product=video` renders). Runs never touch your checkout or branch (work stays under `nanolize-runs/<repository>/`); run `nanolize stop` to shut down leftover background processes.

</details>

## Examples

- **General repositories**: 23 repositories rewritten by *nanolize* across Python, C++, C, Rust, Go, JavaScript, and TypeScript, averaging **45.3% fewer tokens** across 9 full-repo Python benchmarks and **58.8% fewer source tokens** across 14 multi-language repos, with **1,318/1,318** frozen behavior checks passing. Browse the repos under [`github.com/nanolize`](https://github.com/nanolize) and side-by-side demos on the [project page](https://nvlabs.github.io/nanolize/#repos).
- **Code2Video**: Across 23 side-by-side procedural video comparisons (without vs. with *nano-skill*), runs average **51.4% smaller code**, **68.7% fewer session tokens**, and **53.2% lower cost**. Browse the source code under [`nanolize/code2video-nano`](https://github.com/nanolize/code2video-nano) and side-by-side videos on the [Code2Video page](https://nanolize.github.io/nanolize-code2video-page/).

## Documentation

| Guide | Description |
|---|---|
| [Docs Home](https://nvlabs.github.io/nanolize/doc) | Full documentation, concepts, verification model, FAQ, and other agents (e.g. `pi`) |
| [Options & CLI](https://nvlabs.github.io/nanolize/doc/reference/options/) | Run flags (`scope`, `parallel`, `pair`, `carry`, `untested`, `performance`) and CLI reference |
| [Guides](https://nvlabs.github.io/nanolize/doc/guides/run-page/) | Live run page, unattended runs, keeping code unchanged, and Slurm clusters |
| [Product Mode (Code2Video)](docs/product-mode.md) | Video-verified rewrites (`product=video`), visual/exact acceptance, and trace-based need sets |
| [中文手册](docs/manual.zh-CN.md) | Complete Chinese user manual |

## Community

[Join us on Discord](https://discord.gg/dfVuTAB4GD) or scan the QR code on the right for WeChat.

<p align="center">
  <img src="docs/assets/readme/hero/bottom.png" width="100%" alt="Join the nanolize community. Scan the left QR code for Discord or the right one for WeChat.">
</p>

## How to contribute

Pull requests are welcome. Before pushing, run the test suites:

```bash
python -m unittest discover -s tests -v
node --test tests/*.test.cjs tests/*.test.mjs
```

## License
- *nanolize* is released under the Apache 2.0 license.

## Acknowledgement
- [REA](https://github.com/morluto/rea): the plugin structure takes inspiration from REA.
- [codegraph](https://github.com/colbymchenry/codegraph): the structure index of a repository is built by codegraph.
