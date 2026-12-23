# Reproducing the final cut

[Back to the setup commands](../README.md) · [Verification](../VERIFIED.md)

## Picture edit

The source is the long version with the rebuilt launch, the revised Mission Control and landing shots, and the closing title. [edit.json](../reference/edit.json) uses inclusive source ranges. The prefix L distinguishes the five launch scenes from the earlier A–C sound programs.

| Set | Scene | Shots | Frames in the cut |
|---|---|---:|---:|
| LA | The last connections | 2 | 212 |
| LB | Held at full thrust | 6 | 491 |
| LC | The height of the tower | 5 | 351 |
| LD | Through the sound barrier | 5 | 351 |
| LE | The empty ring | 4 | 422 |
| D | Nose to nose | 6 | 562 |
| E | The size of home | 4 | 351 |
| F | One man in Columbia | 4 | 351 |
| G | The yellow square | 5 | 422 |
| H | The answer | 3 | 210 |
| I | A place between rocks | 6 | 843 |
| J | Tranquility Base | 6 | 752 |
| T | The Eagle Has Landed | 1 | 140 |
| | Hold on final credit frame | | 120 |

The launch takes the first 1,827 frames. Within that sequence the edit alternates between LB.S2 and LB.S3. The next 3,491 come from frames 1,547–5,037 of the revised mission edit. H.S2 uses the revised performance and lighting. J.S4 lasts 158 frames, up from 88 in the earlier edit. J.S6 keeps the first 190 frames of its 216-frame shot. The last 14 of those frames fade to black before the title. [assemble.py](../tools/assemble.py) multiplies each RGB channel by a decreasing factor rounded to five decimal places.

The title occupies frames 5,319–5,458. The five black frames at T.S1 66–70 separate the title from the credit card. Frame 140 repeats for another 120 frames. The encoder applies a 0.4-second fade at the start and a 0.6-second fade at the end. The PNG sequence ends with the credit card. The encoded movie fades nearly to black over that hold.

## Building and locking

Each scene has a base, ordered regions, shot contracts and the applicable camera, motion, surface and lighting code. [shots.json](../reference/shots.json) selects the tool versions, durations and 29 finishing passes. Only LA–LE import `kit/pad/shared.py`. T.S1 uses the launch version of `craft.py` and the same `kit/shared.py` as the mission scenes. The two revised shots use the tool versions in `kit/fix`.

The builder passes the selected shot to modules that read `--shot` during import. It packs images and volumes into a base scene. The lock step restores the production Cycles budget from the Blender description. Selected shots receive their last lighting pass and use `graded.blend`. All others use `locked.blend`. The scene steps use eight Blender threads.

The program in [motion.py](../tools/motion.py) prepares desk_a, desk_b, desk_c, stand_a, stand_b, wait_a and wait_b. Both waiting clips have a standing tag and participate in candidate selection. Keep the recorded recipe order. H.S2 builds 22 people. In LB the two swaying cables use the phases of their original noise modifiers. Three welded cable meshes also depend on traversal order. The integer tables in `scenes/LB/cable-order.json` and `cable-indices.npz` restore the order of sag draws and vertex labels for each take. The original code still generates their geometry. In J the ten foil controllers per shot use the seeds recovered from the saved animation keys. The LB noise phases and the J foil motion originally depended on Python's process-specific string hash.

### Volumes

The primary launch simulations run in background Blender processes. The original thread counts are listed by simulation key in [gas-threads.json](../reference/gas-threads.json). The optional [input store](../README.md#optional-launch-simulations) supplies just the primary bakes used for the final shots. Both the reference files and new bakes use the 20-character directory key in `done.json`. The temporary process suffix is dropped before a new cache entry becomes visible. The store is read-only. Misses and derived grids go under `out/build/<shot>/simcache`. Use a new `--out` directory to test a cold solve. Do not set `GAS_PREVIEW` to 1 for production.

After reopening a file, Blender needs physical OpenVDB files to load the grids. The lock, grade, inspection and render steps restore the packed bytes when the adjacent cache is missing. An unpacked directory belongs to one Blender process. Keep the temporary storage local to that host. Source and packed-scene builds can be large, especially for LC.S4.

### Rendering

[The batch list](../reference/sessions.json) preserves the original order within each Blender process. There are 5,635 nominal frames and 22 additional frames used at cuts.

| Shot | Nominal range | Range to render |
|---|---|---|
| D.S6 | 1–61 | −4–66 |
| H.S2 | 1–62 | 1–70 |
| I.S5 | 1–175 | 1–176 |
| J.S2 | 1–67 | 1–70 |

Source names use `1000 × shot number + local frame`. D.S6 at −4 is `out/frames/D/5996.png`. The 158 J.S4 frames use eight interleaved sessions, with zero-based worker `(frame - 1) % 8`. The two manually rendered shots J.S4 and T.S1 use eight threads. The other shots default to twelve. For multiple GPUs, build and lock once, then start separate `render --shot` commands with different `CUDA_VISIBLE_DEVICES` values and distinct shots. Wait for every render before printing graphics.

Each 4K render uses a maximum of 2,048 samples, the saved adaptive settings and a time budget. Speed, scheduling and parallel solvers can alter pixels. A completion JSON is written only after accepting a finite 3840 × 2160 PNG. The title permits intentional dark and flat frames. Compare brightness against [the original frame statistics](../reference/luminance.json) when diagnosing a difference.

## Repainting the graphics

The seven included layouts describe screen positions, tracking and opacity for LA.S1, F.S1, F.S4, H.S3, I.S1, I.S6 and J.S6. The print step composites 42 distinct RGBA layers inside the recorded bounds. J.S6 alone applies a Gaussian blur of 0.8 pixels to the premultiplied color and alpha. The final title and credits use two masks on objects in the 3D scene.

To regenerate the graphics, use [Chrome for Testing headless shell 159.0.8154.6 for Linux x64](https://storage.googleapis.com/chrome-for-testing-public/159.0.8154.6/linux64/chrome-headless-shell-linux64.zip). Install the shared libraries listed in its `deb.deps` or `rpm.deps`, including NSPR, NSS, GTK, Pango, GBM, X11 and ALSA. Use a host that supports the browser sandbox.

```bash
export C2V_BROWSER=/path/to/chrome-headless-shell
./run_all.sh repaint
"$(dirname "$BLENDER")/4.5/python/bin/python3.11" -B scenes/T/press.py
```

Repainting checks all distinct transparent layers against their hashes. The title program reads `scenes/T/design/`, draws the page at frames 7 and 140 and compares `out/proofs/plates.py` with the packed mask source. The JSON files control the copy and typography. Both checks leave the production sources untouched.

## Sound and encoding

All sound edits use 48 kHz stereo at 2,000 sample pairs per picture. [The original sound edit](../reference/sound-original.json) keeps A–J, including the three early scenes whose images were replaced. [The launch edit](../reference/sound-launch.json) uses LA–LE. Offsets refer to the nominal start of each shot in the continuous stem. Preserve short stems and apply padding at the edit. J reads the probe hinge keys from an adjacent copy of `kit/shared.py` using Python's AST.

1. Reconstruct the original 5,001-frame ambience, and the 1,827-frame launch ambience. The revision inserts 70 frames of quiet from J.S4 with 60 ms equal-power joins, retaining 36 additional frames at the end relative to the earlier film length. It contains 5,037 frames.
2. Join the launch to frame 1,547 of the revision. Fade the mission ambience over 14 frames. Append the title ambience and pad the hold with silence.
3. Write 11,156,000 stereo sample pairs to `out/audio/ambience.wav`. Both public masters use this track.
4. Encode H.264 with 24 x264 threads, BT.709 limited range and 256 kbit/s AAC. The 4K master uses CRF 16. The 1920 × 1080 master uses CRF 20. Version and CPU differences can affect the final file hashes.

### Production soundtrack

The original score is excluded. The optional production edit in [audio.py](../tools/audio.py) is retained for users who separately hold the original licensed recording. Only that workflow uses `--with-music` and a local `sound/music/score.mp3`. Keep licensed material out of Git. The public edition requires neither the recording nor this option.

## README pictures

The cover is frame 2,943 of the final 4K master. The twelve-frame overview is in edit order. To extract both without local metadata, run `python3 tools/stills.py out/film/film_4k_no_music.mp4 out/stills`.
