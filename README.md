# Apollo 11 · The Eagle Has Landed

![Eagle in lunar orbit, frame 2943 of the final 4K film](assets/cover.jpg)

The film follows Apollo 11 from the last connections on the launch pad to the lunar module at Tranquility Base. Its closing title reads **The Eagle Has Landed**. The sets, machinery, effects, astronauts and cameras are built in Blender from Python.

The final cut runs **3 minutes 52.417 seconds** at 24 fps. It contains 5,578 frames at 3840 × 2160, drawn from 57 shots in 59 cuts and a five-second hold. The same pictures feed the 1080p editions. Sixteen programs synthesize the sound effects and ambience. The public edition uses these sounds throughout the film.

![Twelve frames from launch, separation, the flight to the Moon and landing](assets/shots.jpg)

[Watch the 4K film and explore the five chapters](https://nanolize.github.io/nano-apollo-11/) · [Shot list and reproduction notes](docs/REPRODUCTION.md) · [Sources and credits](docs/SOURCES.md)

## Quick start

Use Linux x86-64, Bash and Python 3.10 or later. The first check works offline with the standard library.

```bash
git clone --single-branch --branch code2video-apollo-11 https://github.com/NVlabs/nanolize.git apollo-11
cd apollo-11
./run_all.sh check
```

### Install the inputs

Three processed Earth maps are included. The fetch step downloads the remaining 49 inputs from their public sources and verifies all 52 files against the [input manifest](assets/inputs.json). Allow extra space for temporary texture archives and the original NASA images. The tested conversion environment uses Python 3.12.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python3 -m pip install Pillow==13.0.0 numpy==2.5.5
./run_all.sh fetch
./run_all.sh inputs
deactivate
```

For an offline installation from another verified checkout, use `./run_all.sh fetch --from-dir /path/to/checkout`. The directory must contain `assets/`. The downloader skips verified files and refuses to overwrite changed inputs.

### Optional launch simulations

The scene programs can build the launch volumes from scratch. If you already have the original primary bakes, set `C2V_SIMSTORE` to their `simstore/` directory and run `./run_all.sh volumes` to verify the 55 metadata files and 3,754 OpenVDB grids. The store is read-only. Secondary volumes are generated locally. Leave the variable unset for a fresh simulation.

Set `C2V_GAS_TMP` to a local disk with at least 2 GB free per simultaneous Blender process. It defaults to the system temporary directory. Use separate directories on different hosts.

### Set up the renderer

- Use the Linux distribution of **Blender 4.5.17 LTS** with bundled Python 3.11, NumPy 1.26.4, Mantaflow and OpenVDB. No add-on is required. The launcher locates the interpreter beside Blender. Set `C2V_PYTHON` to its full path for other layouts.
- Use **FFmpeg 9.0.2** with PNG, libx264 and AAC support.
- Rendering uses Cycles on an NVIDIA CUDA GPU. The production machines used H100s with 80 GB each. The selected source frames represent about 74 aggregate GPU-hours. Allow ample storage for packed scenes, simulations and 4K frames on a filesystem with symbolic links.
- Chrome is optional. The repository includes all 42 transparent label layers and the title masks. For browser dependencies and regeneration commands see [Repainting the graphics](docs/REPRODUCTION.md#repainting-the-graphics).

```bash
export BLENDER=/path/to/blender
export FFMPEG=/path/to/ffmpeg
./run_all.sh preview --shot T.S1     # build and render the credits
./run_all.sh verify --shot T.S1      # compare the saved scene
./run_all.sh                         # rebuild the full film
```

The default run writes `out/film/film_4k_no_music.mp4` and `out/film/film_1080_no_music.mp4`. Both contain stereo effects and ambience. To build one resolution, use `./run_all.sh all --variant 4k` or `./run_all.sh all --variant 1080`. The production score is excluded. The public build and its checks require no access to it.

## Individual steps

| Command after `./run_all.sh` | Result |
|---|---|
| `check` | Verify source digests, syntax, shots, render batches, caption timing and both sound edits. |
| `inputs` or `volumes` | Check the required inputs or the optional simulation store offline. |
| `prepare` | Check inputs and bake all seven motion candidates for Mission Control. |
| `build` | Prepare the inputs and pack each scene into a Blender file. |
| `lock` | Set Cycles budgets and apply the selected lighting passes to 29 shots. |
| `verify` | Compare saved scenes against the original Blender descriptions. |
| `preview` | Build, lock and render one frame per shot under `out/preview/`. |
| `render` | Replay 604 batches covering 5,657 source frames and write completion receipts. |
| `post` | Print the timed overlays on 614 frames. |
| `sound` | Synthesize 16 stems and assemble the launch, revised descent and final stereo tracks. |
| `verify-sound` | Compare the sound products to the reference hashes. |
| `film` | Conform the frames, fade to the title, hold the credits and encode the masters. |
| `verify-film` | Check the video and audio streams for 4K and the complete MP4 for 1080p. Use `--variant` for one edition. |
| `verify-seq` | Compare every conformed PNG to the original file hashes. |

Use `--shot H.S2` with a scene step or `--out /path/to/work` to change the working directory. The renderer resumes completed frames. Use `--force` after changing a shot. To check the sound or recut an existing final PNG sequence without running Blender's renderer, use the following commands. The sequence must include the transition to the title and the final hold.

```bash
./run_all.sh sound
./run_all.sh verify-sound
./run_all.sh verify-seq --sequence /path/to/sequence
./run_all.sh recut --sequence /path/to/sequence --variant 1080
```

[Reproduction notes](docs/REPRODUCTION.md) cover the edit, effects, sound and encoding. [Verification results](VERIFIED.md) record what was rebuilt and where new renders can vary.
