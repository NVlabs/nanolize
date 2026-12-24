# Nano Code2Video

The standalone [nano-code2video](skill/SKILL.md) skill guides agents through creating procedural video, 3D scenes, shaders and synchronized audio.

Create `nano-code2video/` in your agent’s `skills/` directory and copy the contents of [`skill/`](skill/) into it. Keep the renderer guides in [`references/`](skill/references/) and the capture helper in [`assets/`](skill/assets/) alongside `SKILL.md`.

## nano code2video harness

The [nano code2video harness](harness/README.md) coordinates coding agents, runs Blender on a Slurm cluster and checks the resulting film. The skill above works independently. See the [requirements](harness/docs/QUICKSTART.md), [limitations](harness/docs/LIMITATIONS.md) and [notices](harness/NOTICE) for the v0.1.0 research preview.

The launcher and smoke test require a standalone Git checkout. Follow the [checkout instructions](harness/docs/QUICKSTART.md#2-get-the-tree-and-describe-your-site) from the root of this repository. The harness is distributed here as source and is separate from the nanolize Python package.
