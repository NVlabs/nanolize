# Six short films made with code

![A watch movement, a street after the rain, a fish stall, a film gate, a black hole and a space elevator](assets/cover.jpg)

A watch ticks on an empty bench. A drop falls into a basin. A strip of film slips through a projector.
In these six shorts, Python builds the sets, moves the cameras and synthesizes the sound.
Blender Cycles renders 27 shots at 3840 × 2160 and 24 frames per second. FFmpeg makes the 4K and 1080p cuts.

| Film | Run with | Shots | Final frames | Duration | Original H100 hours¹ |
| --- | --- | ---: | ---: | ---: | ---: |
| [The Watchmaker · 钟表匠](scenes/show_watchmaker/) | `show_watchmaker` | 3 | 360 | 15 s | 12.0 |
| [Street Corner After Rain · 雨后街角（多会话团队版）](scenes/ctl_team/) | `ctl_team` | 3 | 360 | 15 s | 8.9 |
| [Fish Market · 鱼市](scenes/show_fishmarket/) | `show_fishmarket` | 3 | 360 | 15 s | 11.0 |
| [The Projection Booth · 放映室](scenes/booth/) | `booth` | 6 | 720 | 30 s | 8.4 |
| [Black Hole and Accretion Disk · 黑洞与吸积盘](scenes/bhole/) | `bhole` | 5 | 720 | 30 s | 8.4 |
| [Space Elevator · 太空电梯（两场戏）](reference/elev/edit.json) | `elev` | 7 | 676 | 28⅙ s | 9.5 |

¹ Sum of the original per-frame render times. The elevator's [sea platform](scenes/elev_a/) and
[orbital station](scenes/elev_b/) also play on their own as `elev_a` (384 frames) and `elev_b` (336 frames).
The [shot guide](SHOTS.md) shows all 27 shots, the takes used and where the elevator edit trims 44 frames.

## Quick start

Use Linux x86-64 with Bash, Python 3.9 or later, Blender 4.5 LTS and FFmpeg with libx264 and AAC.
The original setup used Blender 4.5.17, its bundled Python 3.11 and NumPy 1.26.4, and FFmpeg 9.0.2.
Rendering needs an NVIDIA GPU with CUDA. Source checks, set construction, scene comparisons and sound
synthesis can run on a CPU. Allow about 20 GB of working space for one film or 80 GB for the whole collection.

```bash
git clone --single-branch --branch code2video-short-films https://github.com/NVlabs/nanolize.git short-films
cd short-films
export BLENDER=/path/to/blender-4.5/blender  # omit if blender is on PATH

./run_all.sh check
./run_all.sh preview show_watchmaker --shot S3
./run_all.sh all show_watchmaker
```

Open `out/preview/show_watchmaker/3060.png` for the movement in the cover image.
The full run writes `film_4k.mp4`, `film_1080.mp4` and `ambience.wav` to `out/film/show_watchmaker/`.
Use any film ID from the table in place of `show_watchmaker`.

The watchmaker, street corner and fish market generate their own textures. **Before building
`booth`, `bhole` or `elev`, run the fetch step** for that film. It downloads the required source images
from the publishers and checks SHA-256. Run `./run_all.sh fetch` once to prepare all six for offline use.
The [material list and credits](materials/README.md) cover 43 downloadable images and four included Earth maps.
All sound is generated locally.

```bash
./run_all.sh fetch elev
./run_all.sh preview elev --scene elev_b --shot S2
./run_all.sh all elev
./run_all.sh sound elev_a
./run_all.sh film elev_a
```

The last two commands use the same rendered frames for the untrimmed first scene.
Use `elev_b` for the other scene. Both remain available after making the combined cut.

## The steps

Run `./run_all.sh STEP FILM` for a single step. The `all` step builds, locks, renders, synthesizes and encodes.

| Step | What it does |
| --- | --- |
| `build` | Assembles each set, camera and animation in `out/build/<scene>/<shot>/base.blend`. |
| `lock` | Restores the shot's sample cap and time limit, then replays its selected lighting and lens pass, if any. |
| `verify` | Compares the locked shots against descriptions of the original Blender files. |
| `preview` | Builds and locks as needed, then renders one full-size middle frame per selected shot in `out/preview/`. |
| `render` | Runs the recorded Blender sessions and writes PNGs to `out/frames/<scene>/`. |
| `sound` | Generates a 48 kHz stereo WAV for the chosen cut. |
| `film` | Reads the frames, edit and WAV and writes both MP4s. |

For example, run `./run_all.sh build booth`, `./run_all.sh lock booth`, then `./run_all.sh verify booth`.
These three steps, `preview` and `render` accept `--shot S1` and `--scene`. Set `FILMS_OUT` to relocate
the output, `FILMS_MATERIALS` to relocate the image library, `FFMPEG` to choose the encoder, or
`FILMS_PYTHON` to select a Python executable with NumPy for sound.

For multiple GPUs, run `GPUS="0 1 2 3" ./run_all.sh all booth`. Completed sessions are reused when the
locked scene is unchanged. An interrupted session restarts from its first frame to preserve frame order.
On two machines with shared output, build and lock once. Run `PART=1/2 ./run_all.sh render booth` on one
and `PART=2/2 ./run_all.sh render booth` on the other. Finish with `sound` and `film` on one machine.

## Reproduction checks

[VERIFIED.md](VERIFIED.md) reports scene comparisons, fresh 4K frames and the audio and encoding results
for each film. The six edits contain 3,196 frames. The original 3,240 source PNGs and encoded movies stay
outside this repository. Rendering is time-limited, so sample counts and noise can vary across runs.

| Directory | Contents |
| --- | --- |
| [scenes](scenes/) | Seven sets, ordered region lists, shot descriptions and the camera and motion code for each shot |
| [kit](kit/) | Materials, procedural motion, optics, skies, gravitational lensing and CUDA setup |
| [sound](sound/) | Seven synthesizers and the edit for the combined elevator soundtrack |
| [tools](tools/) | Material checks, Blender build and render steps, comparison tools and FFmpeg assembly |
| [reference](reference/) | Shot selections, scene descriptions, render order, per-frame statistics, edits and checksums |
| [assets](assets/) | Stills from the original frames for this guide |

AI coding agents wrote the sets, animation and sound. The collection follows the reproduction method in
[Relay Station · 中继站](https://github.com/NVlabs/nanolize/tree/code2video-relay-station).

## The Last Bowl · 最后一碗

The separate [30-second film and its reproduction guide](https://github.com/NVlabs/nanolize/tree/code2video-last-bowl)
remain on their own branch. To run the [verified revision](https://github.com/NVlabs/nanolize/tree/dd7009e1b9b6040785ad69e71068aefbf8f3050d)
from a sibling directory, use the following commands from the root of this checkout.

```bash
git clone --single-branch --branch code2video-last-bowl https://github.com/NVlabs/nanolize.git ../last-bowl
cd ../last-bowl
git checkout --detach dd7009e1b9b6040785ad69e71068aefbf8f3050d
./run_all.sh check
./run_all.sh preview
./run_all.sh
```
