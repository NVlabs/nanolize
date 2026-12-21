<p>
<picture><img src="docs/assets/readme/hero/top.gif" width="100%" align="top"
  alt="nanolize Code with Agents. One coding agent (claude, codex, gemini, deepseek) branching into nanolize for existing repositories and nano-skill for writing lean code and Code2Video from scratch."></picture><picture><img src="docs/assets/readme/hero/row-left.png" width="6.77%" align="top"
  alt=""></picture><a href="https://nvlabs.github.io/nanolize/"><picture><img src="docs/assets/readme/hero/project-page.png" width="15%" align="top"
  alt="Project page"></picture></a><picture><img src="docs/assets/readme/hero/gap-1.png" width="1.041%" align="top"
  alt=""></picture><a href="https://nvlabs.github.io/nanolize/doc"><picture><img src="docs/assets/readme/hero/document.png" width="13.229%" align="top"
  alt="Document"></picture></a><picture><img src="docs/assets/readme/hero/gap-2.png" width="1.041%" align="top"
  alt=""></picture><a href="#quick-start"><picture><img src="docs/assets/readme/hero/quick-start.png" width="13.75%" align="top"
  alt="Quick start"></picture></a><picture><img src="docs/assets/readme/hero/gap-3.png" width="1.041%" align="top"
  alt=""></picture><a href="https://arxiv.org/abs/2612.10354"><picture><img src="docs/assets/readme/hero/tech-report.png" width="14.479%" align="top"
  alt="Tech Report"></picture></a><picture><img src="docs/assets/readme/hero/gap-4.png" width="1.041%" align="top"
  alt=""></picture><a href="https://discord.gg/dfVuTAB4GD"><picture><img src="docs/assets/readme/hero/discord.png" width="11.145%" align="top"
  alt="Discord"></picture></a><picture><img src="docs/assets/readme/hero/gap-5.png" width="1.041%" align="top"
  alt=""></picture><picture><img src="docs/assets/readme/hero/wechat.png" width="11.458%" align="top"
  alt="WeChat"></picture><picture><img src="docs/assets/readme/hero/row-right.png" width="8.95%" align="top"
  alt=""></picture><picture><img src="docs/assets/readme/hero/bottom.png" width="100%" align="top"
  alt="Join the nanolize community to ask questions, share nano repositories, and discuss ideas."></picture>
</p>

## 💡 Start nano. Stay nano.

Write nano code from the start, or rewrite any repo into a nano one.

- ***nano-skill*** is an always-on skill that keeps agent-written code lean from the first pass—across **general software** and **Code2Video** (GLSL, Three.js, Blender, C++).
- ***nanolize*** rewrites any existing repository into a compact nano repo while preserving every behavior you select.

🎬 Watch the *nanolize* video on **[YouTube](https://youtu.be/xcmsp6PqqwI)**.

🎓 Watch the *nanolize* tutorial video on **[YouTube](https://www.youtube.com/watch?v=M8on5zC0rvE)**.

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
