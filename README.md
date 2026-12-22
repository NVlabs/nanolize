# Space Elevator (Two Scenes)

![Car 07 at the orbital station above Earth](assets/cover.jpg)

At dawn, car 07 lifts off a platform at sea. A cut carries the rising motion
into orbit, where the same car comes into view above the lights of Earth.
The last shot is a close-up of the latch.

**7 shots, 676 frames, 28⅙ seconds.** Python builds the set, animates the cameras and synthesizes
the stereo sound. Blender Cycles renders at 3840 × 2160 and 24 frames per second.
FFmpeg makes both the 4K and 1080p movies.

## Quick start

- Linux x86-64, Bash, Python 3.9 or later and about 20 GB of working space.
- Blender 4.5 LTS. The original Linux build of 4.5.17 includes Python 3.11 and NumPy 1.26.4.
- An NVIDIA GPU with CUDA for rendering. Scene construction, comparisons and sound synthesis also work on a CPU.
- FFmpeg with libx264 and AAC. The original used FFmpeg 9.0.2.

The two scenes use 29 distinct images. The checkout includes four processed Earth maps. The fetch step retrieves 25 more images.
Run `./run_all.sh fetch` once to download and verify the inputs. You can then work offline.
See the [image sources, checksums and credits](materials/README.md).

```bash
git clone --single-branch --branch code2video-space-elevator https://github.com/NVlabs/nanolize.git space-elevator
cd space-elevator
export BLENDER=/path/to/blender-4.5/blender  # omit if blender is on PATH

./run_all.sh check
./run_all.sh fetch
./run_all.sh preview --scene elev_b --shot S2  # cover frame
./run_all.sh preview  # one 4K frame from each shot
./run_all.sh          # complete film with sound
```

The first preview writes `out/preview/elev_b/2078.png`.
Find `film_4k.mp4`, `film_1080.mp4` and `ambience.wav` in `out/film/elev/`.

## The shots

![The sea platform and car 07 leaving the dock](assets/elev_a.jpg)

The first four shots follow the car from the [sea platform](scenes/elev_a/).
The first three use the dim pass and the fourth uses shallow focus.
The [harbor sound](sound/elev_a/sound.py) includes terns, rigging and drive motors.

The final three shots take place at the [orbital station](scenes/elev_b/).
The first two use shallow focus, and the third uses the dim pass.
Two [contact pickups](sound/elev_b/sound.py) capture the drive and latch through the frame.

![The approach to the orbital station, car 07 over Earth and the latch](assets/elev_b.jpg)

### Two scenes and the original cut

The default command renders 384 sea-platform frames and 336 orbital-station frames.
The [original edit](reference/elev/edit.json) keeps 360 and 316 respectively. It cuts
from the platform to the orbital station between frames 360 and 361.

| Scene | Shot | Source frames kept | Final timeline |
| --- | --- | ---: | ---: |
| Sea platform | S1 | 1–80 | 1–80 |
| Sea platform | S2 | 1–64 | 81–144 |
| Sea platform | S3 | 9–88 | 145–224 |
| Sea platform | S4 | 1–136 | 225–360 |
| Orbital station | S1 | 1–68 | 361–428 |
| Orbital station | S2 | 5–156 | 429–580 |
| Orbital station | S3 | 1–96 | 581–676 |

Each range includes both endpoints. The [sound edit](sound/synthesize.py) cuts 2,000 samples per frame
at the corresponding offset within each scene, then fades each clip over 720 samples at both ends.
The combined track has 1,352,000 stereo samples.

To render either untrimmed scene on its own, use `./run_all.sh --cut elev_a` for the sea platform
(16 seconds) or `./run_all.sh --cut elev_b` for the orbital station (14 seconds). If the combined
film is already rendered, reuse the frames with these commands.

```bash
./run_all.sh sound --cut elev_a
./run_all.sh film --cut elev_a
./run_all.sh sound --cut elev_b
./run_all.sh film --cut elev_b
```

The two additional movies go to `out/film/elev_a/` and `out/film/elev_b/`.

## How to reproduce the film

The original frames took about 9.5 GPU-hours on H100s in total. To use several GPUs on one machine,
run `GPUS="0 1 2 3" ./run_all.sh`. The script reuses completed render sessions when their inputs match.
An interrupted session restarts from its first frame to keep the recorded order.

| Step | Action |
| --- | --- |
| `./run_all.sh check` | Check the source files, edit, render order and frame records offline. |
| `./run_all.sh build` | Assemble a Blender file for each shot under `out/build/`. |
| `./run_all.sh lock` | Restore the recorded render settings and replay the selected lighting and lens passes. |
| `./run_all.sh verify` | Compare the locked scenes with descriptions of the originals. |
| `./run_all.sh render` | Render 720 source PNGs in 184 recorded sessions under `out/frames/`. |
| `./run_all.sh sound` | Synthesize a stereo WAV at 48 kHz. |
| `./run_all.sh film` | Assemble the [edit](reference/elev/edit.json) and encode both movies. |

To split the render between two machines that share an output directory, build and lock once.
Run `PART=1/2 ./run_all.sh render` on one and `PART=2/2 ./run_all.sh render` on the other.
When both finish, run the sound and film steps on one machine.

Set `FILMS_OUT` to change the output directory, `FFMPEG` to select the encoder, or `FILMS_PYTHON`
to choose a Python executable with NumPy for the sound step.

## Source and verification

Start with the [sea platform](scenes/elev_a/contracts.json) and [orbital station](scenes/elev_b/contracts.json). The [scene code](scenes/) lays out the set in `base.py`,
runs the `region_*.py` modules in the order given by `regions.json`, and animates the shots in
`shot_s*.py`. The [kit](kit/) supplies the shared Blender helpers. The [tools](tools/) build,
compare, render and encode the film. The [sound directory](sound/) contains the synthesizers.

[VERIFIED.md](VERIFIED.md) records the scene comparisons, per-shot 4K previews, soundtrack and
encoding tests. Time-limited Cycles renders can vary in sample count and noise. The original
PNG sequence and movies are excluded. The JPEGs on this page are stills from the original film.

AI coding agents wrote the scene, camera and sound code.
