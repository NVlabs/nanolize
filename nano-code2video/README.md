# Nano Code2Video

Choose the workflow that fits your project.

| Goal | Start here | Requirements |
|---|---|---|
| Guide one coding agent through a procedural video | [Nano Code2Video skill](skill/SKILL.md) | An agent that loads skills and the tools for your chosen renderer |
| Coordinate agents, compare shots and render a film on a cluster | [nano code2video harness](harness/README.md) | Linux, Slurm, shared storage and Blender. The first smoke test runs on a CPU node. |
| Simplify an existing video project and compare its output | [nanolize product mode](../docs/product-mode.md) | An existing render command and the nanolize CLI |

## Standalone skill

Create `nano-code2video/` in your agent’s `skills/` directory and copy the contents of [`skill/`](skill/) into it. Keep the [renderer guides](skill/references/) and [capture helper](skill/assets/) alongside `SKILL.md`.

## nano code2video harness

The **v0.1.0 research preview** ships as source. The launcher takes a snapshot of a whole Git repository, so [extract a standalone checkout](harness/docs/QUICKSTART.md#2-get-the-tree-and-describe-your-site) before you start. Installing the skill or the nanolize Python package leaves the harness separate.

[First run](harness/README.md#quick-start) · [Historical results](harness/docs/RESULTS.md) · [Limitations](harness/docs/LIMITATIONS.md) · [Apache-2.0](harness/LICENSE) · [Third-party notices](harness/NOTICE)
