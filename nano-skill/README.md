# nano-skill

Standalone, zero-daemon skills that keep agent-written code lean from the first pass. Copy them into your agent's `skills/` directory:

- **`nano-coding`**: always-on rules for general software (flat layouts, no single-caller wrappers, types and boundaries kept).
- **`nano-code2video`**: compactness and A/V-parity rules for procedural video, 3D, shaders and synced audio (with `references/` and `assets/`).

These are separate from the *nanolize* plugin skills in [`src/skills/`](../src/skills/), which the plugin loads for repository rewrites.
